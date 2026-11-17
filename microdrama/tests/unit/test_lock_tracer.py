"""Unit tests for the LOCK-ORDER §7 tracer's parsing and rule engine (P0;
A2 fix round 1: the A2R-11/12/13 probes)."""

from __future__ import annotations

import pytest

import lock_tracer as lt


class _Store(lt.TracerStore):
    def __init__(self, mode: str = "record") -> None:
        super().__init__(mode)


class _StubTx:
    """Answers the tracer's plain-read identity probes."""

    def __init__(
        self,
        seasons: dict[str, str] | None = None,
        accounts: dict[str, dict[str, str]] | None = None,
        reservations: dict[str, str] | None = None,
    ) -> None:
        self._seasons = seasons or {}
        self._accounts = accounts or {}
        self._reservations = reservations or {}

    def fetchone(self, sql: str, params):  # noqa: ANN001, ANN202
        key = str(params[0])
        if "FROM episodes" in sql or "FROM season_extensions" in sql:
            season = self._seasons.get(key)
            return None if season is None else {"season_id": season}
        # join probes first (their sql contains the JOINed table's name too)
        if "FROM budget_category_allocations" in sql:
            account = self._accounts.get(key, {})
            season = account.get("season_id")
            return None if season is None else {"season_id": season}
        if "FROM reservations r" in sql:
            season = self._reservations.get(key)
            return None if season is None else {"season_id": season}
        if "FROM account_cap_amendments" in sql:
            account = self._accounts.get(key, {})
            season = account.get("season_id")
            return None if season is None else {"season_id": season}
        if "FROM budget_accounts" in sql:
            if "scope_kind" in sql:
                account = self._accounts.get(key, {})
                return {"scope_kind": account.get("scope_kind", "EPISODE")}
            if "parent_account_id" in sql:
                account = self._accounts.get(key, {})
                return {
                    "parent_account_id": account.get("parent_account_id"),
                    "scope_kind": account.get("scope_kind", "EPISODE"),
                }
            account = self._accounts.get(key, {})
            season = account.get("season_id")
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
    # one season's 7b block.
    stub = _StubTx(
        accounts={"a": {"season_id": "s1"}},
        reservations={"r1": "s1"},
    )
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe(
            "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a",)
        )


def test_lo1_7b_interleaved_accounts_refused_v13() -> None:
    # A2R-6: v1.3 rank 7b is per-season FAMILY BLOCKS, not per-account chains —
    # account A → A's categories → account B inside one season refuses (all of
    # the season's accounts precede the deeper families).
    stub = _StubTx(accounts={"a1": {"season_id": "s1"}, "a2": {"season_id": "s1"}})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a1",))
    trace.observe(
        "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a1",)
    )
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a2",))


def test_lo1_7b_season_blocks_in_season_order() -> None:
    # v1.3: complete per-season blocks in season_id order — season s2's block
    # may not start while s1's is still open, and vice versa.
    stub = _StubTx(accounts={"a2": {"season_id": "s2"}, "a1": {"season_id": "s1"}})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a2",))
    with pytest.raises(lt.LockOrderViolation, match="season_id order"):
        trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a1",))


def test_lo1_7b_within_family_step_keys_envelope_last() -> None:
    # v1.3 rank 7b (A2R-6): steps by step_key, THEN the episode_production
    # envelope — and a step may not follow the envelope.
    stub = _StubTx(accounts={"a": {"season_id": "s1"}})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    trace.observe(
        "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
        ("s1", "step_05"),
    )
    trace.observe(
        "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
        ("s1", "step_06"),
    )
    trace.observe(
        "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
        ("s1", "episode_production"),
    )
    with pytest.raises(lt.LockOrderViolation, match="within-family"):
        trace.observe(
            "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
            ("s1", "step_07"),
        )


def test_lo1_7b_descending_step_keys_refused() -> None:
    stub = _StubTx(accounts={"a": {"season_id": "s1"}})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    trace.observe(
        "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
        ("s1", "step_06"),
    )
    with pytest.raises(lt.LockOrderViolation, match="within-family"):
        trace.observe(
            "SELECT * FROM budget_steps WHERE season_id = %s AND step_key = %s FOR UPDATE",
            ("s1", "step_05"),
        )


def test_lo1_7b_season_before_children_kind_aware() -> None:
    # The SEASON aggregate precedes its children whatever their ids; a child
    # precedes the SEASON only at the tracer's peril.
    stub = _StubTx(
        accounts={
            "child": {"season_id": "s1", "scope_kind": "EPISODE", "parent_account_id": "agg"},
            "agg": {"season_id": "s1", "scope_kind": "SEASON"},
        }
    )
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("agg",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("child",))
    descending = _trace(mode="enforce", stub=stub)
    descending.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("child",))
    with pytest.raises(lt.LockOrderViolation, match="within-family"):
        descending.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("agg",))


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


def test_lo3_composite_two_param_identity_checked_per_candidate() -> None:
    # A2R-12's probe: the ancestry-constrained TWO-parameter episode-track lock
    # keeps its composite identity — while only ANOTHER season's guard is held,
    # the lock raises (the pre-fix tracer discarded multi-parameter identities).
    stub = _StubTx({"ep-of-b": "season-B"})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE", ("season-A",))
    with pytest.raises(lt.LockOrderViolation, match="LO-3"):
        trace.observe(
            "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
            "WHERE et.episode_id = %s AND e.season_id = %s FOR UPDATE OF et",
            ("ep-of-b", "season-B"),
        )


def test_lo4_nonwaiting_held_lock_counts_in_later_checks() -> None:
    # A2R-12's probe: a job acquired with SKIP LOCKED, then a WAITING lock of a
    # lower rank — the non-waiting acquisition is exempt as an acquisition but
    # counts as held (LO-4), so the later waiting lock is an LO-1 inversion.
    trace = _trace(mode="enforce")
    trace.observe("SELECT id FROM jobs WHERE id = %s FOR UPDATE SKIP LOCKED", ("j1",))
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe("SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE", ("e1",))


def test_schema_qualified_tables_normalize() -> None:
    # A2R-12's probe: 'public.reservations' resolved to table 'public' with no
    # rank before; schema-qualified names now normalize to their tables.
    stub = _StubTx(accounts={"a": {"season_id": "s1"}})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe("SELECT * FROM public.pod_leases WHERE id = %s FOR UPDATE", ("lease-1",))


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
    lt.REGISTRY["W-test"] = {
        "callers": ["test_record_mode_never_raises"],
        "rules": {"LO-1"},
        "targets": None,
        "held_any": None,
    }
    try:
        trace = _trace(mode="record")
        trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))
        trace.observe("SELECT * FROM jobs WHERE id = %s FOR UPDATE", ("j1",))
        violations = _store_violations(trace)
        assert [v.rule for v in violations] == ["LO-1"]
        assert violations[0].classification == "W-test"
    finally:
        lt.REGISTRY.pop("W-test", None)


# --- the SQL-function registry (LO-C6) and same-identity re-entrancy (A2R-13) ---------------------


class _JsonbLike:
    """Stands in for the jsonb() bind wrapper on the step-deltas parameter."""

    def __init__(self, obj) -> None:  # noqa: ANN001
        self.obj = obj


_CALL = "SELECT * FROM md_apply_cap_amendment(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"


def _amendment_call(trace, account, predecessor, step_deltas) -> None:
    trace.observe(
        _CALL,
        (
            account,
            predecessor,
            10,
            20,
            "{}",
            _JsonbLike(step_deltas) if step_deltas is not None else None,
            "owner",
            "session",
            "reason",
            "key",
            "amend",
        ),
    )


def test_sql_function_call_resolves_concrete_identities() -> None:
    # A2R-13: the call counts as acquiring the declared sequence with every
    # entry resolved to a CONCRETE identity from the parameters — a parentless
    # pre-LOCK setup amendment skips the parent entry, a NULL predecessor skips
    # the tip, and the step keys arrive sorted (v1.3 7b).
    stub = _StubTx(accounts={"acct": {"season_id": "s1", "scope_kind": "SEASON_SETUP"}})
    trace = _trace(stub=stub)
    _amendment_call(trace, "acct", None, {"step_02": 5, "step_01": 4})
    assert [(e.target, e.key) for e in trace.held] == [
        ("season_budget_mutex", "s1"),
        ("budget_accounts", "acct"),
        ("budget_steps", "step_01"),
        ("budget_steps", "step_02"),
        ("budget_category_allocations", "acct"),
    ]


def test_sql_function_reentrancy_only_for_the_same_identity() -> None:
    # A2R-13's probe: the caller holds season A's mutex/account/categories and
    # calls an amendment for ACCOUNT B (season B) — same tables, different rows:
    # NOT re-entrant; the function's season-B mutex acquisition happens while
    # season A's 7b block is held and raises.
    stub = _StubTx(
        accounts={
            "acctA": {"season_id": "sA", "scope_kind": "EPISODE", "parent_account_id": "aggA"},
            "aggA": {"season_id": "sA", "scope_kind": "SEASON"},
            "acctB": {"season_id": "sB", "scope_kind": "EPISODE", "parent_account_id": "aggB"},
            "aggB": {"season_id": "sB", "scope_kind": "SEASON"},
        }
    )
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT 1 FROM season_budget_mutex WHERE season_id = %s FOR UPDATE", ("sA",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("aggA",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("acctA",))
    trace.observe(
        "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("acctA",)
    )
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        _amendment_call(trace, "acctB", None, None)


def test_sql_function_reentrant_for_the_callers_prelocked_rows() -> None:
    # The §5 protocol shape: the caller pre-locks the verified chain — the
    # function's re-acquisitions of THOSE rows are no-ops; only the step and
    # category entries land as new (in-order) acquisitions.
    stub = _StubTx(
        accounts={
            "acct": {"season_id": "s1", "scope_kind": "EPISODE", "parent_account_id": "agg"},
            "agg": {"season_id": "s1", "scope_kind": "SEASON"},
        }
    )
    trace = _trace(stub=stub)
    trace.observe("SELECT 1 FROM season_budget_mutex WHERE season_id = %s FOR UPDATE", ("s1",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("agg",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("acct",))
    trace.observe(
        "SELECT * FROM account_cap_amendments WHERE account_id = %s "
        "ORDER BY account_revision DESC LIMIT 1 FOR UPDATE",
        ("acct",),
    )
    before = len(trace.held)
    _amendment_call(trace, "acct", "tip-id", None)
    fresh = trace.held[before:]
    assert [(e.target, e.key) for e in fresh] == [
        ("budget_category_allocations", "acct"),
    ]


def test_classification_w1_and_k3_are_not_shadowed() -> None:
    # A2R-11: W1 matches ONLY the ruled V1 begin shape (a reservations FOR SHARE
    # hold beneath the 6a advisories); the publishing-rearm K3 shape — the same
    # lock_linked statement under provider_operations — is NOT W1. V1-LOCKFIX
    # fixed K3 and removed its registry entry, so that shape now classifies as
    # unclassified: enforce mode raises on it (the fixed rearm takes the 6a
    # advisories before any 6c row, so nothing produces it any more).
    store = _Store("record")
    w1 = store.classify(
        "LO-1",
        "provider_ops.lock_linked <- provider_ops.begin <- test_w1",
        "advisory:md-job",
        ["reservations key=r1 mode=SHARE waiting=true"],
    )
    k3 = store.classify(
        "LO-1",
        "provider_ops.lock_linked <- provider_ops.resubmit_allowed <- "
        "service.PublishingService._rearm_absent <- test_k3",
        "advisory:md-job",
        ["provider_operations key=op1 mode=UPDATE waiting=true"],
    )
    assert w1 == "W1"
    assert k3 == "unclassified"


def test_classification_w2_function_level_only() -> None:
    # A2R-11: W2 matches the §5-named benchmark call sites; a same-module
    # caller outside the ruled domain does not inherit the waiver.
    store = _Store("record")
    assert (
        store.classify(
            "LO-1",
            "benchmark_service.BenchmarkService._lock_gate_rows <- test",
            "budget_accounts",
        )
        == "W2"
    )
    assert (
        store.classify(
            "LO-1",
            "benchmark_service.BenchmarkService.some_new_method <- test",
            "budget_accounts",
        )
        == "unclassified"
    )
    assert (
        store.classify("LO-1", "experimental_world.build <- test", "budget_accounts")
        == "unclassified"
    )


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

"""The LOCK-ORDER.md v1.3 §7 lock-order tracer — TEST-ONLY, never imported by production.

Wraps the transaction object the test suites use (``Database.transaction`` yields a
``Tx``; ``install_lock_tracer`` swaps in ``TracingTx``) and records every explicit
lock statement:

- ``SELECT … FOR UPDATE | FOR NO KEY UPDATE | FOR SHARE | FOR KEY SHARE
  [OF alias] [SKIP LOCKED | NOWAIT]`` — the table is resolved from FROM/JOIN
  aliases (and the ``OF`` alias when present);
- ``pg_advisory_xact_lock`` / ``pg_try_advisory_xact_lock`` with
  ``hashtextextended(%s, seed)`` — classified by seed, and for seed 0 / 451050 by
  the key prefix (``md-job:``, ``md-reservation:``, ``review-intake:``,
  ``story-v2:``, ``keyframe-preflight:``);
- registered lock-taking SQL functions (``md_apply_cap_amendment``): a call counts
  as acquiring the function's declared internal sequence (LO-C6).

For each transaction the tracer applies LO-1 (ranks and, where the key is a
statement parameter, within-rank key order), LO-2 (billing-advisory plan first),
LO-3 (the *specific* guard: an episode/extension child lock resolves its owning
season with a plain read and requires that season's season_tracks row to be held;
a billing row lock requires its own advisory key), LO-4 (non-waiting
acquisitions are exempt as acquisitions but count as held), LO-5 (no lock-mode
upgrades on a row already held weaker), the §4 leaf families (no ranked waiting
acquisition may follow a leaf lock) and the §5 waivers. LO-6 exempts rows the
transaction itself inserted (ids captured from ``INSERT … RETURNING``).

Modes (env ``MD_LOCK_TRACER``, read at install time):

- ``record``   — never raises; every violation is recorded; a session report is
                 written to ``MD_LOCK_TRACER_REPORT`` (the bootstrap run);
- ``enforce``  — a violation not covered by the REGISTRY raises
                 ``LockOrderViolation`` out of the statement, naming the
                 transaction (caller path), the held set and the statement.

The REGISTRY maps classifications (W1..W3; the C1..C3 and K1/K1b/K2/K3 baseline and
known-defect entries were removed with their violating sequences, by the A2 build and
V1-LOCKFIX) to caller-path signatures. Waivers never raise and are never marked safe;
every other violation raises in enforce mode.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from microdrama.persistence.db import Database, IsolationLevel, Row, Tx

# --- ranks (LOCK-ORDER §2) --------------------------------------------------------------------
# Encoded as comparable (major, minor) tuples. The documented order
# 1 < 2a < 2b < 3 < 4 < 5 < 6a < 6b < 6c < 7a < 7b < leaf
# maps to 1 < 2 < 3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < 99.

RANK_IDEMPOTENCY = (1, 0)
RANK_2A = (2, 0)  # season_tracks (L27)
RANK_2B = (2, 1)  # season_extensions (L28)
RANK_3 = (3, 0)  # episode_tracks (L29)

# rank 4 scope domain rows: seasons → episodes → gate_activations →
# management_actions/approvals → platform_posts
_TABLES_4 = {
    "seasons": 0,
    "episodes": 1,
    "gate_activations": 2,
    "management_actions": 3,
    "approval_events": 3,
    "approvals": 3,
    "feedback_events": 3,
    "revision_notes": 3,
    "platform_posts": 4,
}

RANK_5 = (5, 0)  # jobs (L26)

# LOCK-ORDER §3 (v1.4, B) guard row: tables whose row locks are guarded by the
# owning season's L27 row (season_tracks). The B1 trio (B1 §8, OB-2c) joins the
# episode/extension children: every B writer holds the owning season's
# season_tracks FOR UPDATE first, so a waiting lock on any of these tables
# without that guard held is an LO-3 breach. v3_llm_prompts is a standalone
# short transaction (B1 §8 row 4) and is deliberately NOT registered here — not
# LEAF, not unregistered-in-the-guard-family, exactly unguarded.
L27_GUARDED_TABLES = frozenset(
    {
        "episode_tracks",
        "season_extensions",
        "v3_story_documents",
        "v3_episode_story_bindings",
        "v3_generation_rounds",
    }
)
RANK_6A = (6, 0)  # tag 0, md-job:{job_id} (L5)
RANK_6A_RES = (6, 1)  # tag 0, md-reservation:{reservation_id} (L6)

# 6b billing advisories, seed order 451045 → 451046 → 451047 → 451048 → 451049 →
# 451050 → 451051 (L9..L15); each family a block, keys as text ascending (LO-2).
_SEED_TO_6B = {451045: 0, 451046: 1, 451047: 2, 451048: 3, 451049: 4, 451050: 5, 451051: 6}

# rank 6c billing/provider rows: queries → buckets → postings/finalizations →
# provider_operations → pod_leases (N2R4-3)
_TABLES_6C = {
    "runpod_billing_queries": 0,
    "runpod_billing_buckets": 1,
    "runpod_billing_budget_postings": 2,
    "runpod_billing_budget_finalizations": 2,
    "provider_operations": 3,
    "pod_leases": 4,
}

RANK_7A = (9, 0)  # season_budget_mutex (L17)

# rank 7b per season: SEASON account → child accounts → budget_steps →
# budget_category_allocations → reservations (charges/receipts are inserts, last)
_TABLES_7B = {
    "budget_accounts": 0,
    "budget_steps": 1,
    "budget_category_allocations": 2,
    "reservations": 3,
}

LEAF = (99, 0)

# Every legal budget_steps key (0033's CHECK), for multi-parameter key pickup.
_STEP_KEYS = frozenset(
    {
        "step_01",
        "step_02",
        "step_03",
        "step_04",
        "step_05",
        "step_06",
        "step_07",
        "step_08",
        "step_09",
        "step_10",
        "launch",
        "episode_production",
    }
)


def _step_order_key(step_key: str) -> tuple[int, str]:
    """LOCK-ORDER v1.3 rank 7b: production steps by ``step_key``, THEN the
    ``episode_production`` envelope row (A2R-6 — 'episode_production' sorts
    first lexicographically but is locked last)."""
    return (1, "") if step_key == "episode_production" else (0, step_key)


TABLE_RANKS: dict[str, tuple[int, int]] = {
    "idempotency_records": RANK_IDEMPOTENCY,
    "season_tracks": RANK_2A,
    "season_extensions": RANK_2B,
    "episode_tracks": RANK_3,
    **{table: (4, sub) for table, sub in _TABLES_4.items()},
    "jobs": RANK_5,
    **{table: (8, sub) for table, sub in _TABLES_6C.items()},
    "season_budget_mutex": RANK_7A,
    **{table: (10, sub) for table, sub in _TABLES_7B.items()},
    # §4 leaf families
    "v2_contract_documents": LEAF,  # L32
    "rate_limit_buckets": LEAF,  # L34
    "domain_events": LEAF,  # L2 rows (after the outbox advisory)
    # LOCK-ORDER §4 L2: "A6a adds intent / attempt inserts only" to the outbox leaf
    # family — classified as leaves so a ranked acquisition after one is a breach
    "notification_intents": LEAF,
    "notification_attempts": LEAF,
    **{
        table: LEAF
        for table in (
            "benchmark_experiments",
            "benchmark_samples",
            "benchmark_seals",
            "benchmark_authorizations",
            "benchmark_acquisitions",
            "benchmark_dispatch_slots",
            "benchmark_reservation_links",
            "benchmark_uploads",
            "benchmark_screenings",
            "benchmark_billing_evidence",
        )
    },  # L35, only inside W2's scope
}

# Families whose single-statement keys are compared for ascending order inside one
# transaction (LOCK-ORDER §2 order-inside-the-rank columns). Advisory families
# (seed:*) are key-ordered too (LO-2 sorted blocks). budget_accounts is excluded:
# the SEASON account precedes its children but is not id-comparable with them.
KEY_ORDERED_TABLES = frozenset(
    {
        "season_tracks",
        "season_extensions",
        "episode_tracks",
        "jobs",
        "season_budget_mutex",
        "budget_steps",
        "budget_category_allocations",
        "reservations",
    }
)

# Fact-map lock ids for the W2 shared-lock table (LOCK-ORDER §5 W2).
LOCK_IDS: dict[str, str] = {
    "seed:451051": "L15",
    "budget_accounts": "L18",
    "budget_category_allocations": "L19",
    "reservations": "L20",
    "provider_operations": "L24",
    "pod_leases": "L25",
}

_MODE_ORDER = {"KEY SHARE": 1, "SHARE": 2, "NO KEY UPDATE": 3, "UPDATE": 4}

_LOCK_CLAUSE_RE = re.compile(
    r"FOR\s+(NO\s+KEY\s+UPDATE|KEY\s+SHARE|UPDATE|SHARE)"
    r"(?:\s+OF\s+([A-Za-z_]\w*))?(?:\s+(SKIP\s+LOCKED|NOWAIT))?",
    re.IGNORECASE,
)
_FROM_JOIN_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)?)", re.IGNORECASE
)
_ALIAS_DEF_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)?)\s+"
    r"(?:AS\s+)?([a-zA-Z_]\w*)\b",
    re.IGNORECASE,
)


def _normalize_table(name: str | None) -> str | None:
    """A2R-12: schema-qualified names normalize to their table ('public.'
    and any other schema prefix is stripped — the ranks key on tables)."""
    if name is None:
        return None
    return name.rsplit(".", 1)[-1] if "." in name else name


_KEYWORDS_AFTER_TABLE = frozenset(
    {
        "where",
        "on",
        "using",
        "order",
        "group",
        "limit",
        "for",
        "join",
        "left",
        "right",
        "inner",
        "outer",
        "full",
        "cross",
        "union",
        "values",
        "set",
        "returning",
        "and",
        "or",
        "not",
        "exists",
        "select",
        "with",
        "offset",
        "distinct",
        "lateral",
    }
)
_ADVISORY_RE = re.compile(r"pg_(try_)?advisory_xact_lock\s*\(", re.IGNORECASE)
_HASHTEXT_RE = re.compile(r"hashtextextended\s*\(\s*%s\s*,\s*(\d+)\s*\)", re.IGNORECASE)
_INSERT_RE = re.compile(r"^\s*INSERT\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)", re.IGNORECASE)

# LO-C6: declared internal lock sequences of lock-taking SQL functions. A call
# counts as acquiring this sequence, with every entry resolved to a CONCRETE
# lock identity from the call's parameters (A2R-13: re-entrancy holds only for
# the same identity — same table AND same row/key — never another row of the
# same table). The integration test compares the COMPLETE parsed locking
# sequence of pg_get_functiondef with this declaration: every FOR UPDATE
# statement, in order, with the multi-row ORDER BY requirement of v1.3 7b.
SQL_FUNCTION_DECLARATIONS: dict[str, tuple[dict[str, Any], ...]] = {
    "md_apply_cap_amendment": (
        {
            "table": "season_budget_mutex",
            "resolve": "season_of_account",  # p_account_id -> its season
            "optional": False,
            "multi_row": False,
        },
        {
            "table": "budget_accounts",
            "resolve": "parent_of_account",  # skipped when the account has no parent
            "optional": True,
            "multi_row": False,
        },
        {
            "table": "budget_accounts",
            "resolve": "direct",  # p_account_id itself
            "optional": False,
            "multi_row": False,
        },
        {
            "table": "account_cap_amendments",
            "resolve": "tip_by_account",  # skipped when p_predecessor_id IS NULL
            "optional": True,
            "multi_row": False,
        },
        {
            "table": "budget_steps",
            "resolve": "step_deltas_keys",  # one concrete identity per key, sorted
            "optional": True,
            "multi_row": True,  # v1.3 7b: the body's lock query must ORDER BY
        },
        {
            "table": "budget_category_allocations",
            "resolve": "direct",
            "optional": False,
            "multi_row": True,  # v1.3 7b: ORDER BY required
        },
    ),
}

# LOCK-ORDER §3 guard rows: (guarded table → (advisory target, same-key meaning)).
_ADVISORY_GUARDS: dict[str, str] = {
    "runpod_billing_queries": "seed:451045",  # L21 under L9, same query_id
    "runpod_billing_buckets": "seed:451046",  # L22 under L10, same bucket identity
    "runpod_billing_budget_postings": "seed:451047",  # L23 under L11
    "runpod_billing_budget_finalizations": "seed:451048",  # L23 under L12
}


@dataclass
class LockEvent:
    seq: int
    kind: str  # "row" | "advisory" | "sqlfn"
    target: str  # table / "seed:<n>" / "fn:<name>"
    rank: tuple[int, int] | None
    key: str | None
    mode: str
    waiting: bool
    statement: str
    caller: str
    context: str | None = None  # the statement's first bind parameter (identity
    # context: for lock_step statements this is the season the step belongs to)

    def describe(self) -> str:
        return f"{self.target} key={self.key} mode={self.mode} waiting={self.waiting}"


@dataclass
class Violation:
    rule: str
    caller: str
    statement: str
    detail: str
    held: list[str]
    classification: str = "unclassified"


def _normalize_mode(token: str) -> str:
    return " ".join(token.upper().replace("\n", " ").split())


def _caller_path(depth_limit: int = 9) -> str:
    """Innermost-out caller qualnames (microdrama + test frames), ``A <- B`` joined."""
    frame = sys._getframe(2)
    parts: list[str] = []
    while frame is not None and len(parts) < depth_limit:
        module = frame.f_globals.get("__name__", "")
        qual = frame.f_code.co_qualname
        if module.startswith(("_pytest", "pytest", "pluggy")) or module == "threading":
            break
        if module == __name__ or module == "microdrama.persistence.db":
            frame = frame.f_back
            continue
        short = module.rsplit(".", 1)[-1]
        parts.append(f"{short}.{qual}" if module.startswith("microdrama.") else qual)
        frame = frame.f_back
    return " <- ".join(parts)


class TxTrace:
    """Per-transaction lock state and the LO rule checks."""

    def __init__(self, store: TracerStore, readonly: bool) -> None:
        self.store = store
        self.readonly = readonly
        self.seq = 0
        self.held: list[LockEvent] = []
        self.own_ids: dict[str, set[str]] = {}
        self.row_modes: dict[tuple[str, str], int] = {}
        self.in_benchmark_domain = False
        self.tx: TracingTx | None = None
        self._candidate_keys: list[str] = []  # this statement's bind parameters

    # -- statement entry points ----------------------------------------------------------

    def observe(self, sql: str, params: Any, result_row: Row | None = None) -> None:
        if _ADVISORY_RE.search(sql) is not None:
            self._observe_advisory(sql, params)
            return
        match = _LOCK_CLAUSE_RE.search(sql)
        if match is not None:
            self._observe_row_lock(sql, params, match)
            return
        insert = _INSERT_RE.match(sql)
        if insert is not None and re.search(r"\bRETURNING\b", sql, re.IGNORECASE):
            table = insert.group(1)
            if result_row is not None and "id" in result_row:
                self.own_ids.setdefault(table, set()).add(str(result_row["id"]))
            return
        for name in SQL_FUNCTION_DECLARATIONS:
            if re.search(rf"\b{re.escape(name)}\s*\(", sql):
                if "pg_get_functiondef" in sql or "::regprocedure" in sql:
                    return  # a catalog lookup ABOUT the function, not a call of it
                self._observe_sql_function(name, sql, params)
                return

    def _next_event(
        self,
        kind: str,
        target: str,
        rank: tuple[int, int] | None,
        key: str | None,
        mode: str,
        waiting: bool,
        statement: str,
    ) -> LockEvent:
        self.seq += 1
        return LockEvent(
            self.seq, kind, target, rank, key, mode, waiting, statement, _caller_path()
        )

    def _observe_advisory(self, sql: str, params: Any) -> None:
        advisory_match = _ADVISORY_RE.search(sql)
        assert advisory_match is not None
        try_lock = bool(advisory_match.group(1))
        hash_match = _HASHTEXT_RE.search(sql)
        key = params[0] if isinstance(params, (tuple, list)) and params else None
        text_key = str(key) if key is not None else None
        seed = int(hash_match.group(1)) if hash_match is not None else None
        target: str
        rank: tuple[int, int] | None
        if seed == 0 and text_key is not None:
            if text_key.startswith("md-job:"):
                target, rank = "advisory:md-job", RANK_6A
            elif text_key.startswith("md-reservation:"):
                target, rank = "advisory:md-reservation", RANK_6A_RES
            else:
                # review-intake:* / story-v2:* — §4 L7/L8 leaf families
                target = f"advisory:seed0:{text_key.split(':', 1)[0]}"
                rank = LEAF
        elif seed == 451050 and text_key is not None and text_key.startswith("keyframe-preflight:"):
            target, rank = "advisory:keyframe-preflight", LEAF  # §4 L14 leaf (disjoint inputs)
        elif seed in _SEED_TO_6B:
            target, rank = f"seed:{seed}", (7, _SEED_TO_6B[seed])
        else:
            # A plain-integer session/xact advisory (the outbox dispatcher, L2).
            target, rank = "advisory:int", LEAF
        self._acquire(
            self._next_event("advisory", target, rank, text_key, "ADVISORY", not try_lock, sql)
        )

    def _observe_row_lock(self, sql: str, params: Any, match: re.Match[str]) -> None:
        mode = _normalize_mode(match.group(1))
        of_alias = match.group(2)
        nonwait = match.group(3) is not None
        alias_map: dict[str, str] = {}
        for table, alias in _ALIAS_DEF_RE.findall(sql):
            table = _normalize_table(table) or table
            if alias.lower() not in _KEYWORDS_AFTER_TABLE and alias.lower() != table.lower():
                alias_map[alias.lower()] = table
        table = _normalize_table(
            alias_map.get(of_alias.lower(), of_alias)
            if of_alias
            else next(iter(_FROM_JOIN_RE.findall(sql)), None)
        )
        if table is None:
            return
        # A2R-12: retain the ACTUAL identity — every bind parameter is a
        # candidate key (multi-parameter queries keep their composite identity;
        # guard checks probe each candidate), and budget_steps statements pick
        # the parameter that names the step.
        candidates = (
            [str(item) for item in params] if isinstance(params, (tuple, list)) and params else []
        )
        # The comparison key is only set where it is an UNAMBIGUOUS row
        # identity: a single-parameter statement names its row directly, and a
        # budget_steps statement names its step. A multi-row block statement
        # (multi-parameter, no step param) carries no single key: its ORDER BY
        # is the v1.3 requirement, checked on the statement (A2R-6).
        key: str | None = None
        if table == "budget_steps":
            step_params = [item for item in candidates if item in _STEP_KEYS]
            key = step_params[0] if step_params else None
        elif len(candidates) == 1:
            key = candidates[0]
        context = candidates[0] if candidates and candidates[0] != key else None
        self._candidate_keys = candidates  # for the LO-3 guard probes
        event = self._next_event("row", table, TABLE_RANKS.get(table), key, mode, not nonwait, sql)
        event.context = context
        self._acquire(event)
        self._candidate_keys = []

    def _observe_sql_function(self, name: str, sql: str, params: Any) -> None:
        """LO-C6: a call counts as acquiring the declared internal sequence,
        with every entry resolved to a CONCRETE identity from the call's
        parameters (A2R-13). Re-entrancy holds only for the same table AND
        the same key — the caller's pre-locked rows — never for another row
        of the same table."""
        call_params = [item for item in params] if isinstance(params, (tuple, list)) else []
        for event in self._resolve_sqlfn_events(name, sql, call_params):
            self._acquire(event)

    def _resolve_sqlfn_events(self, name: str, sql: str, call_params: list[Any]):
        events: list[LockEvent] = []
        for entry in SQL_FUNCTION_DECLARATIONS[name]:
            table = entry["table"]
            identities: list[str | None]
            if entry["resolve"] == "season_of_account":
                season = self._plain_read(
                    "SELECT season_id FROM budget_accounts WHERE id = %s", call_params[0]
                )
                if season is None:
                    continue  # the function itself raises; nothing is locked
                identities = [str(season)]
            elif entry["resolve"] == "parent_of_account":
                row = self._plain_read_two(
                    "SELECT parent_account_id, scope_kind FROM budget_accounts WHERE id = %s",
                    call_params[0],
                )
                if row is None or row[0] is None or row[1] == "SEASON":
                    continue  # no parent lock: the aggregate, or a pre-LOCK child
                identities = [str(row[0])]
            elif entry["resolve"] == "tip_by_account":
                if not call_params[1]:
                    continue  # no predecessor: no tip row exists to lock
                identities = [str(call_params[0])]
            elif entry["resolve"] == "step_deltas_keys":
                raw = (
                    getattr(call_params[5], "obj", call_params[5]) if len(call_params) > 5 else None
                )
                if not isinstance(raw, Mapping) or not raw:
                    continue
                identities = sorted(str(key) for key in raw)
            else:  # direct: the account itself
                identities = [str(call_params[0])]
            for identity in identities:
                event = self._next_event(
                    "row", table, TABLE_RANKS.get(table), identity, "SQLFN", True, sql
                )
                if entry["resolve"] == "season_of_account":
                    event.context = identity  # the resolved season id
                events.append(event)
        return events

    def _plain_read(self, sql: str, param: Any) -> Any:
        if self.tx is None:
            return None
        try:
            row = self.tx.fetchone(sql, (param,))
        except Exception:  # noqa: BLE001 - a failed probe read must never mask the trace
            return None
        return None if row is None else next(iter(row.values()))

    def _plain_read_two(self, sql: str, param: Any) -> tuple[Any, Any] | None:
        if self.tx is None:
            return None
        try:
            row = self.tx.fetchone(sql, (param,))
        except Exception:  # noqa: BLE001
            return None
        if row is None:
            return None
        values = list(row.values())
        return (values[0], values[1]) if len(values) >= 2 else None

    # -- rule engine ---------------------------------------------------------------------

    def _acquire(self, event: LockEvent) -> None:
        if event.kind == "row" and event.key is not None:
            own = self.own_ids.get(event.target)
            if own is not None and event.key in own:
                return  # LO-6: this transaction inserted the row; the lock cannot wait
        # Re-entrancy (LO-2's clause, corrected by A2R-13): re-acquiring the
        # SAME lock identity — same table AND same row/key — cannot wait
        # (Postgres no-ops it) and is not re-recorded. Another row of the same
        # table is a NEW acquisition: a SQL function's internal locks re-enter
        # only where its caller pre-locked that very row, and the function's
        # internal order is pinned by the LO-C6 pg_get_functiondef body test.
        if any(h.target == event.target and h.key == event.key for h in self.held):
            self._check_lo5(event)
            return
        # Most specific rules first: a 6b-after-7 breach is LO-2 (and also an
        # LO-1 rank inversion); a ranked-after-leaf breach is the LEAF rule.
        self._check_leaf_after(event)
        self._check_lo2(event)
        self._check_lo1(event)
        self._check_guards(event)
        self._check_lo5(event)
        self.held.append(event)
        self.store.record(event, self)

    def _check_lo1(self, event: LockEvent) -> None:
        rank = event.rank
        if rank is None or not event.waiting or rank == LEAF:
            return  # unranked table, LO-4 non-waiting acquisition, or a leaf (§4 rule)
        if event.target in _ADVISORY_GUARDS:
            # LOCK-ORDER §3: a guarded row (L21/L22/L23) may be locked at any point
            # once its guard advisory is held — its cycle-safety comes from the guard
            # (checked by _check_guards), never from the rank order.
            return
        if rank[0] == 10:
            self._check_lo1_7b(event)
            return
        for held_lock in self.held:
            # LO-4: a non-waiting acquisition is exempt AS an acquisition, but
            # the lock counts as held for every later check — no waiting filter.
            if held_lock.rank is None or held_lock.rank == LEAF:
                continue
            if held_lock.target in _ADVISORY_GUARDS:
                continue  # same §3 exemption, in the held direction
            if held_lock.rank > rank:
                self._violation(
                    "LO-1",
                    event,
                    f"{event.target} (rank {rank}) acquired while {held_lock.target} "
                    f"(rank {held_lock.rank}) is held",
                )
                return
            if (
                held_lock.rank == rank
                and held_lock.target == event.target
                and (event.target in KEY_ORDERED_TABLES or event.target.startswith("seed:"))
                and held_lock.key is not None
                and event.key is not None
                and event.key < held_lock.key
            ):
                self._violation(
                    "LO-1",
                    event,
                    f"{event.target} key {event.key} acquired after key {held_lock.key} "
                    f"(within-rank key order)",
                )
                return

    def _check_lo1_7b(self, event: LockEvent) -> None:
        """Rank 7b per LOCK-ORDER v1.3 (A2R-6): the tracer enforces the v1.3
        order, not per-account chains.

        Inside one season the families are a monotone block: budget_accounts
        (the SEASON row first — kind-aware, then children by id) → budget_steps
        (step_key order, the episode_production envelope LAST) → categories →
        reservations. A transaction spanning several seasons takes complete
        per-season blocks in season_id order: a new season's 7b block may not
        start while a lexicographically smaller season's 7b locks are held.
        """
        rank = event.rank
        assert rank is not None
        season = self._season_of_7b(event)
        if season is None:
            return  # unresolvable identity: the code's own guards still apply
        held_same_family = [h for h in self.held if h.rank == rank and h.key is not None]
        for held_lock in self.held:
            # LO-4: non-waiting acquisitions count as held here too
            if held_lock.rank is None or held_lock.rank[0] != 10:
                continue
            if held_lock.target in _ADVISORY_GUARDS:
                continue
            held_season = self._season_of_7b(held_lock)
            if held_season is None:
                continue
            if held_season != season:
                if held_season > season:
                    self._violation(
                        "LO-1",
                        event,
                        f"{event.target} (season {season}) acquired while season "
                        f"{held_season}'s 7b block is still held (per-season blocks "
                        "in season_id order)",
                    )
                    return
                continue  # an earlier season's block: fine
            if held_lock.rank[1] > rank[1]:
                self._violation(
                    "LO-1",
                    event,
                    f"{event.target} (rank {rank}) acquired after {held_lock.target} "
                    f"(rank {held_lock.rank}) inside season {season}'s 7b block",
                )
                return
        # within-family key comparison (restored, A2R-12): the v1.3 §2 order
        # inside each family — budget_accounts kind-aware (SEASON before
        # children), budget_steps with the envelope last, reservations by id
        if event.key is not None and event.target != "budget_category_allocations":
            order = self._family_order_key(event.target, event.key)
            for held_lock in held_same_family:
                if held_lock.target != event.target or held_lock.key is None:
                    continue
                if self._season_of_7b(held_lock) != season:
                    continue
                if order < self._family_order_key(held_lock.target, held_lock.key):
                    self._violation(
                        "LO-1",
                        event,
                        f"{event.target} key {event.key} acquired after key "
                        f"{held_lock.key} (within-family order inside season {season}'s "
                        "7b block)",
                    )
                    return

    def _season_of_7b(self, event: LockEvent) -> str | None:
        """The 7b row's owning season, resolved with a plain read (identity)."""
        if self.tx is None or event.key is None:
            return None
        if event.target == "budget_steps" and event.context is not None:
            return event.context  # the lock_step statement's season parameter
        sql_by_table = {
            "budget_accounts": "SELECT season_id FROM budget_accounts WHERE id = %s",
            "budget_steps": None,
            "budget_category_allocations": (
                "SELECT a.season_id FROM budget_category_allocations c "
                "JOIN budget_accounts a ON a.id = c.account_id "
                "WHERE c.account_id = %s"
            ),
            "reservations": (
                "SELECT a.season_id FROM reservations r "
                "JOIN budget_accounts a ON a.id = r.account_id WHERE r.id = %s"
            ),
            "account_cap_amendments": (
                "SELECT a.season_id FROM account_cap_amendments m "
                "JOIN budget_accounts a ON a.id = m.account_id WHERE m.account_id = %s"
            ),
        }
        sql = sql_by_table.get(event.target)
        if sql is None:
            return None
        try:
            row = self.tx.fetchone(sql, (event.key,))
        except Exception:  # noqa: BLE001 - a failed probe read must never mask the trace
            return None
        return None if row is None else str(next(iter(row.values())))

    def _family_order_key(self, table: str, key: str) -> tuple[int, str]:
        """The v1.3 §2 within-family comparison key for one 7b row identity."""
        if table == "budget_steps":
            return _step_order_key(key)
        if table == "budget_accounts":
            # kind-aware: the SEASON aggregate precedes its children (its id is
            # unordered against theirs); children compare by id
            kind = self._plain_read("SELECT scope_kind FROM budget_accounts WHERE id = %s", key)
            return (0 if kind == "SEASON" else 1, key)
        return (0, key)

    def _check_lo2(self, event: LockEvent) -> None:
        rank = event.rank
        if rank is None or rank[0] != 7 or not event.waiting:
            return
        for held_lock in self.held:
            if held_lock.rank is not None and held_lock.rank[0] in (8, 9, 10):
                self._violation(
                    "LO-2",
                    event,
                    f"billing advisory {event.target} taken after rank-{held_lock.rank[0]} "
                    f"lock {held_lock.target} (plan first: all 6b keys before 6c/7 locks)",
                )
                return

    def _check_leaf_after(self, event: LockEvent) -> None:
        rank = event.rank
        if rank is None or not event.waiting or rank == LEAF:
            return
        for held_lock in self.held:
            if held_lock.rank == LEAF:  # LO-4: waiting or not, a held leaf blocks
                self._violation(
                    "LEAF",
                    event,
                    f"ranked lock {event.target} acquired after leaf lock {held_lock.target}",
                )
                return

    def _check_guards(self, event: LockEvent) -> None:
        if event.kind != "row":
            return
        if event.target in L27_GUARDED_TABLES:
            # A2R-12: EVERY bind parameter of the statement is a candidate
            # identity — a multi-parameter query keeps its composite identity.
            # An ancestry-constrained query (LOCK-ORDER §3 LO-C2: ``… AND
            # e.season_id = %s``) names the guarding season AS a parameter: when
            # that season's track row is held the guard holds, and a scope that
            # mismatches the constraint simply locks nothing (the code refuses —
            # A-T9's NOWAIT probe is that oracle). Otherwise every candidate
            # that resolves as an episode/extension must have its owning
            # season's track row held.
            candidates = self._candidate_keys or ([event.key] if event.key else [])
            if not candidates:
                return
            for candidate in candidates:
                if any(h.target == "season_tracks" and h.key == candidate for h in self.held):
                    return  # the query's own season constraint is guarded
            seasons = {
                season
                for season in (self._guard_season_for(event.target, c) for c in candidates)
                if season is not None
            }
            if not seasons:
                return  # nothing resolvable: the lock finds nothing; the code raises
            missing = [
                season
                for season in seasons
                if not any(h.target == "season_tracks" and h.key == season for h in self.held)
            ]
            if missing:
                self._violation(
                    "LO-3",
                    event,
                    f"{event.target} {event.key} (seasons {sorted(seasons)}) locked without "
                    f"those seasons' season_tracks rows held",
                )
            return
        guard_target = _ADVISORY_GUARDS.get(event.target)
        if guard_target is not None and not any(
            h.target == guard_target and h.key == event.key for h in self.held
        ):
            self._violation(
                "LO-3",
                event,
                f"{event.target} row locked without its guard advisory {guard_target} "
                f"for the same key held",
            )

    def _guard_season_for(self, table: str, key: str | None) -> str | None:
        """Plain-read ancestry: the guarded row's owning season (LO-C2; §3 (v1.4, B))."""
        if self.tx is None or key is None:
            return None
        try:
            if table == "episode_tracks":
                row: Row | None = self.tx.fetchone(
                    "SELECT season_id FROM episodes WHERE id = %s", (key,)
                )
                return None if row is None else str(row["season_id"])
            if table == "season_extensions":
                row = self.tx.fetchone(
                    "SELECT season_id FROM season_extensions WHERE id = %s", (key,)
                )
                return None if row is None else str(row["season_id"])
            if table == "v3_generation_rounds":
                return self._season_of_scope(key)
            if table == "v3_story_documents":
                doc = self.tx.fetchone(
                    "SELECT planning_scope_id FROM v3_story_documents "
                    "WHERE record_id = %s ORDER BY version DESC LIMIT 1",
                    (key,),
                )
                return None if doc is None else self._season_of_scope(
                    str(doc["planning_scope_id"])
                )
            if table == "v3_episode_story_bindings":
                binding = self.tx.fetchone(
                    "SELECT season_id FROM v3_episode_story_bindings WHERE episode_id = %s",
                    (key,),
                )
                return None if binding is None else str(binding["season_id"])
        except Exception:  # noqa: BLE001 - a failed probe read must never mask the trace
            return None
        return None  # pragma: no cover - unreachable via _check_guards

    def _season_of_scope(self, scope: str) -> str | None:
        """A planning scope resolves to its owning season: season scopes ARE the
        season id; extension scopes resolve through season_extensions (B7's
        writers use those; the guard chain holds either way)."""
        assert self.tx is not None
        try:
            season: Row | None = self.tx.fetchone(
                "SELECT id FROM seasons WHERE id = %s", (scope,)
            )
            if season is not None:
                return scope
            extension = self.tx.fetchone(
                "SELECT season_id FROM season_extensions WHERE id = %s", (scope,)
            )
        except Exception:  # noqa: BLE001 - a failed probe read must never mask the trace
            return None
        return None if extension is None else str(extension["season_id"])

    def _check_lo5(self, event: LockEvent) -> None:
        if event.kind != "row" or event.key is None or event.mode not in _MODE_ORDER:
            return
        strength = _MODE_ORDER[event.mode]
        previous = self.row_modes.get((event.target, event.key))
        if previous is not None and strength > previous:
            self._violation(
                "LO-5",
                event,
                f"{event.target} {event.key} upgraded to {event.mode} after a weaker lock",
            )
        self.row_modes[(event.target, event.key)] = max(previous or 0, strength)

    def _violation(self, rule: str, event: LockEvent, detail: str) -> None:
        held = [h.describe() for h in self.held]
        classification = self.store.classify(rule, event.caller, event.target, held)
        self.store.record_violation(
            Violation(rule, event.caller, event.statement.strip(), detail, held, classification)
        )
        if self.store.mode == "enforce" and classification == "unclassified":
            raise LockOrderViolation(
                f"lock-order violation [{rule}] in {event.caller}: {detail}\n"
                f"statement: {event.statement.strip()[:400]}\n"
                f"held: {', '.join(held) or '(nothing)'}"
            )


class LockOrderViolation(AssertionError):
    """A LOCK-ORDER rule breach the REGISTRY does not cover (enforce mode)."""


# --- the registry (LOCK-ORDER §5 waivers; v1.3 + V1-LOCKFIX) -------------------------------------
# Each entry matches the precise ruled path AND the violation shape: the rule,
# the offending lock target, and (where the ruling names it) a required shape
# of the held set (A2R-11). Caller patterns are substrings of the full
# "inner <- outer" path. W1..W3 are waivers. The K1/K1b/K2/K3 known defects
# were fixed and their entries removed by V1-LOCKFIX (see the registry tail).
# Classifications cite LOCK-ORDER §5 and the A2 build report's bootstrap
# table (the evidence).

REGISTRY: dict[str, dict[str, Any]] = {
    # "classification-id": {
    #   "callers": [...],              # caller-path substrings of the ruled path
    #   "rules": {...},                # the ruled violation rule(s)
    #   "targets": {...} or None,      # the offending lock target(s)
    #   "held_any": [(target, mode-substr or None), ...] or None,
    # }
    "W1": {
        # LOCK-ORDER §5 W1: V1 begin/resubmit ONLY — the 6a advisories taken
        # while THIS transaction holds the SAME V1 reservation FOR SHARE. The
        # held-shape requirement is what separates W1 from K3 (whose 6a-after
        # 6c composition holds provider_operations, not a FOR SHARE hold).
        "callers": ["provider_ops.begin", "provider_ops.resubmit"],
        "rules": {"LO-1"},
        "targets": {"advisory:md-job", "advisory:md-reservation"},
        "held_any": [("reservations", "SHARE")],
    },
    "W2": {
        # LOCK-ORDER §5 W2: the T031 benchmark domain — the named §5 call sites
        # (function-level, not whole classes/modules: A2R-11) plus the canonical
        # resolve_podless_create wrapper. Unproven-by-construction (the B-3
        # ruling accepts it on the 40P01 rollback argument); never marked safe.
        "callers": [
            "benchmark_service.BenchmarkService._lock_gate_rows",
            "benchmark_service.BenchmarkService.sweep",
            "benchmark_service.BenchmarkService.resolve_create",
            "benchmark_experiments.ExperimentBudgetService.reserve_linked",
            "resolve_podless_create",
        ],
        "rules": {"LEAF", "LO-1", "LO-2"},
        "targets": None,
        "held_any": None,
    },
    # The C1/C2/C3 baseline classifications of the bootstrap were removed by the
    # A2 P4 fix commit together with the violating sequences (LOCK-ORDER §5's
    # "existing inversions the A2 build fixes"): the sites now raise again if a
    # regression reintroduces the old order. Their evidence lives in the A2
    # build report's bootstrap table.
    #
    # The K1/K1b/K2/K3 known-defect entries were removed by V1-LOCKFIX together
    # with the violating orders (season before any episode row in
    # IdentityLocks.create_lock / StoryService._claim_episode /
    # ReviewService._gate2_action / ReferencesService._claim; episode before its
    # platform_posts row in the publishing submit/poll/reconcile outcome
    # transactions; the 6a advisories before any 6c row in _rearm_absent): the
    # sites raise again on any regression. Their evidence and race tests live in
    # v1-lockfix-REPORT.md and tests/unit/references/test_lock_order_races.py +
    # tests/unit/publishing/test_publishing_lock_races.py.
}


class TracerStore:
    """Session-wide accumulation: violations, W2 sequences and the shared-lock table."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self._lock = threading.Lock()
        self.violations: list[dict[str, Any]] = []
        self.benchmark_sequences: list[list[dict[str, Any]]] = []
        self.lock_id_taken: dict[str, dict[str, list[str]]] = {}

    def classify(
        self,
        rule: str,
        caller: str,
        target: str,
        held: list[str] | None = None,
    ) -> str:
        """First registry entry whose precise ruled path AND violation shape
        both match (A2R-11): the rule, the offending target, and — where the
        ruling names it — a required shape of the held set."""
        for classification, entry in REGISTRY.items():
            if not any(pattern in caller for pattern in entry["callers"]):
                continue
            if rule not in entry["rules"]:
                continue
            targets = entry.get("targets")
            if targets is not None and target not in targets:
                continue
            required = entry.get("held_any")
            if required is not None:
                held = held if held is not None else []
                if not any(
                    any(
                        req_target in description
                        and (req_mode is None or f"mode={req_mode}" in description)
                        for description in held
                    )
                    for req_target, req_mode in required
                ):
                    continue
            return classification
        return "unclassified"

    def record(self, event: LockEvent, trace: TxTrace) -> None:
        if not event.waiting:
            return
        with self._lock:
            lock_id = LOCK_IDS.get(event.target)
            if lock_id is not None:
                bucket = self.lock_id_taken.setdefault(lock_id, {})
                bucket.setdefault(event.target, []).append(event.caller)
            if "benchmark" in event.caller or "resolve_podless_create" in event.caller:
                trace.in_benchmark_domain = True

    def record_violation(self, violation: Violation) -> None:
        with self._lock:
            self.violations.append(
                {
                    "rule": violation.rule,
                    "caller": violation.caller,
                    "statement": violation.statement[:600],
                    "detail": violation.detail,
                    "held": violation.held[-12:],
                    "classification": violation.classification,
                }
            )

    def record_sequence(self, trace: TxTrace) -> None:
        # MD_LOCK_TRACER_SEQ=1 records every transaction's sequence (a debugging
        # aid for the build; the default keeps only the W2 benchmark domain's).
        if not trace.in_benchmark_domain and os.environ.get("MD_LOCK_TRACER_SEQ") != "1":
            return
        with self._lock:
            self.benchmark_sequences.append(
                [
                    {
                        "target": e.target,
                        "key": e.key,
                        "mode": e.mode,
                        "waiting": e.waiting,
                        "caller": e.caller,
                    }
                    for e in trace.held
                    if e.waiting
                ]
            )

    def report(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": self.mode,
                "violations": self.violations,
                "benchmark_sequences": self.benchmark_sequences,
                "lock_id_taken": {
                    lock: {target: sorted(set(callers)) for target, callers in by_target.items()}
                    for lock, by_target in sorted(self.lock_id_taken.items())
                },
            }


STORE: TracerStore | None = None


def store() -> TracerStore:
    global STORE
    if STORE is None:
        STORE = TracerStore(os.environ.get("MD_LOCK_TRACER", "enforce"))
    return STORE


# --- the tracing Tx ---------------------------------------------------------------------------


class TracingTx(Tx):
    """A ``Tx`` whose statements are observed by the lock-order tracer."""

    def __init__(self, conn: Any, trace: TxTrace) -> None:
        super().__init__(conn)
        self._trace = trace
        trace.tx = self

    def execute(self, sql: str, params: Any = None) -> int:  # type: ignore[override]
        result = super().execute(sql, params)
        self._trace.observe(sql, params)
        return result

    def fetchone(self, sql: str, params: Any = None) -> Row | None:  # type: ignore[override]
        row = super().fetchone(sql, params)
        self._trace.observe(sql, params, result_row=row)
        return row

    def fetchall(self, sql: str, params: Any = None) -> list[Row]:  # type: ignore[override]
        rows = super().fetchall(sql, params)
        self._trace.observe(sql, params)
        return rows

    def fetchval(self, sql: str, params: Any = None) -> Any:  # type: ignore[override]
        row = super().fetchone(sql, params)
        self._trace.observe(sql, params, result_row=row)
        return None if row is None else next(iter(row.values()))


# Captured at import time, before install_lock_tracer() swaps the class attribute.
_ORIGINAL_TRANSACTION = Database.transaction


def _traced_transaction(
    self: Database,
    *,
    isolation: IsolationLevel = IsolationLevel.READ_COMMITTED,
    readonly: bool = False,
) -> Any:
    @contextmanager
    def cm() -> Iterator[TracingTx]:
        with _ORIGINAL_TRANSACTION(self, isolation=isolation, readonly=readonly) as tx:
            trace = TxTrace(store(), readonly)
            try:
                yield TracingTx(tx.conn, trace)
            finally:
                store().record_sequence(trace)

    return cm()


def install_lock_tracer() -> TracerStore:
    """Install the tracing transaction for every Database in this process."""
    tracer_store = store()
    if getattr(Database, "_md_lock_tracer_installed", False):
        return tracer_store
    Database.transaction = _traced_transaction  # type: ignore[method-assign]
    Database._md_lock_tracer_installed = True  # type: ignore[attr-defined]
    return tracer_store


def write_report(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(store().report(), handle, indent=1, sort_keys=True)

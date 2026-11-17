"""The LOCK-ORDER.md v1.1 §7 lock-order tracer — TEST-ONLY, never imported by production.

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

The REGISTRY maps classifications (C1..C8, W1..W3, K1, K2, ``pending-ruling``) to
caller-path signatures. Known defects (K1/K2) and pending rulings never raise,
and are never marked safe.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from collections.abc import Iterator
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
_FROM_JOIN_RE = re.compile(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", re.IGNORECASE)
_ALIAS_DEF_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+(?:AS\s+)?([a-zA-Z_]\w*)\b", re.IGNORECASE
)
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

_SQL_FUNCTIONS: dict[str, tuple[tuple[tuple[int, int], str], ...]] = {
    # LO-C6: declared internal lock sequences of lock-taking SQL functions. A call
    # counts as acquiring this sequence. P3's test compares this declaration with
    # a parse of pg_get_functiondef — the function body can never drift from its
    # declared 7a → 7b sequence.
    "md_apply_cap_amendment": (
        (RANK_7A, "season_budget_mutex:{season}"),
        ((10, 0), "budget_accounts:{parent-if-child}"),
        ((10, 0), "budget_accounts:{account}"),
        ((10, 0), "account_cap_amendments:{tip}"),
        ((10, 1), "budget_steps:{named}"),
        ((10, 2), "budget_category_allocations:{account}"),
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
        self._chain_start = 0  # index of the newest 7b account-chain start
        self.tx: TracingTx | None = None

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
        for name in _SQL_FUNCTIONS:
            if re.search(rf"\b{re.escape(name)}\s*\(", sql):
                self._observe_sql_function(name, sql)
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
            if alias.lower() not in _KEYWORDS_AFTER_TABLE and alias.lower() != table.lower():
                alias_map[alias.lower()] = table
        table = (
            alias_map.get(of_alias.lower(), of_alias)
            if of_alias
            else next(iter(_FROM_JOIN_RE.findall(sql)), None)
        )
        if table is None:
            return
        key = str(params[0]) if isinstance(params, (tuple, list)) and len(params) == 1 else None
        self._acquire(
            self._next_event("row", table, TABLE_RANKS.get(table), key, mode, not nonwait, sql)
        )

    def _observe_sql_function(self, name: str, sql: str) -> None:
        for rank, target in _SQL_FUNCTIONS[name]:
            self._acquire(self._next_event("sqlfn", target, rank, None, "SQLFN", True, sql))

    # -- rule engine ---------------------------------------------------------------------

    def _acquire(self, event: LockEvent) -> None:
        if event.kind == "row" and event.key is not None:
            own = self.own_ids.get(event.target)
            if own is not None and event.key in own:
                return  # LO-6: this transaction inserted the row; the lock cannot wait
        # Re-entrancy: re-acquiring a lock this transaction already holds cannot
        # wait (Postgres no-ops it) — LO-2's re-entrant clause. A SQL-function
        # call (LO-C6) re-locks the very rows its caller pre-locked under §5's
        # protocol, so a declared target matches any held lock on that table:
        # the templated targets carry no key, and the function's internal order
        # is separately pinned by the LO-C6 pg_get_functiondef body test.
        base_target = event.target.split(":{", 1)[0] if event.kind == "sqlfn" else None
        reentrant = any(
            (h.kind == event.kind and h.target == event.target and h.key == event.key)
            or (base_target is not None and h.target == base_target)
            for h in self.held
        )
        if not reentrant:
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
            if not held_lock.waiting or held_lock.rank is None or held_lock.rank == LEAF:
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
        """Rank 7b: per-account chains (LOCK-ORDER §2 rank 7b's order-inside-rank).

        Within one season: the SEASON row, then per child account: account →
        budget_steps → categories → reservations. A NEW account key opens a fresh
        chain (deeper sublevels of prior accounts may be held); inside a chain the
        sublevels are monotone — a reservation may not precede its account's
        categories (C3). Child-account id order across a multi-account chain is
        enforced by the code's ``ORDER BY id`` (LO-8's review regime): the SEASON
        parent's id is unordered against its children, so the tracer cannot
        compare keys generically.
        """
        rank = event.rank
        assert rank is not None
        if rank[1] == 0:  # a budget_accounts row: a new chain opens here
            self._chain_start = len(self.held)
            return
        # a deeper 7b family: monotone inside the current account's chain only
        start = self._chain_start
        for held_lock in self.held[start:]:
            if not held_lock.waiting or held_lock.rank is None or held_lock.rank[0] != 10:
                continue
            if held_lock.target in _ADVISORY_GUARDS:
                continue
            if held_lock.rank[1] > rank[1]:
                self._violation(
                    "LO-1",
                    event,
                    f"{event.target} (rank {rank}) acquired after {held_lock.target} "
                    f"(rank {held_lock.rank}) inside one account's 7b chain",
                )
                return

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
            if held_lock.rank == LEAF and held_lock.waiting:
                self._violation(
                    "LEAF",
                    event,
                    f"ranked lock {event.target} acquired after leaf lock {held_lock.target}",
                )
                return

    def _check_guards(self, event: LockEvent) -> None:
        if event.kind != "row":
            return
        if event.target in ("episode_tracks", "season_extensions"):
            season = self._guard_season_for(event.target, event.key)
            if season is None:
                return  # missing row: the lock finds nothing; the traced code raises anyway
            if not any(h.target == "season_tracks" and h.key == season for h in self.held):
                self._violation(
                    "LO-3",
                    event,
                    f"{event.target} {event.key} (season {season}) locked without that "
                    f"season's season_tracks row held",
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
        """Plain-read ancestry: the episode's/extension's owning season (LO-C2)."""
        if self.tx is None or key is None:
            return None
        try:
            if table == "episode_tracks":
                row: Row | None = self.tx.fetchone(
                    "SELECT season_id FROM episodes WHERE id = %s", (key,)
                )
            elif table == "season_extensions":
                row = self.tx.fetchone(
                    "SELECT season_id FROM season_extensions WHERE id = %s", (key,)
                )
            else:  # pragma: no cover - unreachable via _check_guards
                return None
        except Exception:  # noqa: BLE001 - a failed probe read must never mask the trace
            return None
        return None if row is None else str(row["season_id"])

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
        classification = self.store.classify(rule, event.caller, event.target)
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


# --- the registry (LOCK-ORDER §5 waivers + known defects + pending rulings) --------------------
# Caller-path signatures are matched as substrings of the full "inner <- outer"
# path. Classifications come from the bootstrap run and cite LOCK-ORDER ids.
# K1/K2 are known defects (never safe); W1..W3 are waivers; ``pending-ruling:``
# entries await the orchestrator and never raise and never count as safe.

REGISTRY: dict[str, list[str]] = {
    # "classification-id": [caller-path substrings, ...]
    #
    # Populated from the bootstrap run at 307a81e (the A2 build report's P0
    # table is the evidence; every entry below cites a LOCK-ORDER §5/§6 id or
    # is a pending-ruling NEW item). C1/C2/C3 are the baseline classification
    # of the sites the A2 build FIXES: the fix commit that removes the violating
    # sequence also removes the entry, so a regression of the fix raises again.
    #
    # LOCK-ORDER §5 waivers:
    "W1": [  # V1 begin: reservation FOR SHARE (7b) before the 6a advisories
        "provider_ops._lock_linked",
    ],
    "W2": [  # the T031 benchmark domain (LOCK-ORDER §5 W2; unproven pending the
        # orchestrator's ruling from the bootstrap table — never marked safe)
        "benchmark_service.BenchmarkService",
        "benchmark_experiments.ExperimentBudgetService",
        "experimental_world.",
        "resolve_podless_create",
    ],
    # LOCK-ORDER §5 known defects (V1-LOCKFIX owns the fixes; never safe):
    "K1": [  # episode → season (create_lock vs _claim_episode cycle)
        "identity_lock.IdentityLocks.create_lock",
        "service.StoryService._claim_episode",
    ],
    "K2": [  # platform_posts before the episode (publishing submit/poll)
        "service.PublishingService._mark_publishing",
        "service.PublishingService._maybe_complete_episode",
    ],
    # The C1/C2/C3 baseline classifications of the bootstrap were removed by the
    # A2 P4 fix commit together with the violating sequences (LOCK-ORDER §5's
    # "existing inversions the A2 build fixes"): the sites now raise again if a
    # regression reintroduces the old order. Their evidence lives in the A2
    # build report's bootstrap table.
    #
    # NEW bootstrap findings the orchestrator has not ruled on yet (never safe,
    # never silently waived — the A2 report carries the evidence):
    "pending-ruling:NEW-1-references-claim-episode-season": [
        # episodes locked before seasons, the K1 shape at a call site LOCK-ORDER's
        # K1 does not name (references/service.py's episode claim)
        "service.ReferencesService._claim",
    ],
    "pending-ruling:NEW-2-publishing-rearm-6a-after-6c": [
        # PublishingService._rearm_absent → resubmit_allowed: platform_posts (4)
        # → provider_operations (6c) → md-job/md-reservation advisories (6a)
        "service.PublishingService._rearm_absent",
    ],
}


class TracerStore:
    """Session-wide accumulation: violations, W2 sequences and the shared-lock table."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self._lock = threading.Lock()
        self.violations: list[dict[str, Any]] = []
        self.benchmark_sequences: list[list[dict[str, Any]]] = []
        self.lock_id_taken: dict[str, dict[str, list[str]]] = {}

    def classify(self, rule: str, caller: str, target: str) -> str:
        for classification, patterns in REGISTRY.items():
            if any(pattern in caller for pattern in patterns):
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

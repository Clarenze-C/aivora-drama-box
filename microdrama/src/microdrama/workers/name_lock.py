"""The worker name lock and incarnation fence (A3 §5.1, N3-9/N3R3-3).

One dedicated session connection per worker process holds a session-level
``pg_try_advisory_lock`` on the process's configured name. The connection is
opened OUTSIDE every pool and never used inside a data transaction, so the lock
has no ordering interaction with any audited transaction (LOCK-ORDER §7's
worker-name-lock row): it is released only by an explicit close or by the
process's death (connection drop included), which is exactly what lets a
same-name replacement start the moment the old holder is gone.

The incarnation fence is the companion: the runtime leases under
``<name>#<incarnation token>`` — a process-unique identity minted at startup —
so a disconnected old process can never act on its same-name replacement's
leases even though they share the readable name (``lease_owner`` string equality
in ``JobService._holds_lease`` then authenticates the incarnation, not the
reusable worker string).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import psycopg


class WorkerNameHeld(Exception):
    """Another live process holds the name; the CLI exits 2 naming the holder."""

    def __init__(self, name: str, holder: str) -> None:
        super().__init__(f"worker name {name!r} is already held by {holder}")
        self.name = name
        self.holder = holder


class WorkerOwnershipLost(Exception):
    """The name-lock connection is gone: this process no longer owns its name.

    Raised before every new claim and every guarded write; the worker exits
    non-zero rather than run unowned (the A6b ownership-loss discipline applied
    to the name lock).
    """


def lease_identity(name: str, incarnation: str | None) -> str:
    """The lease identity a worker leases under: ``name#incarnation`` when the
    process minted a token, the bare name otherwise (V1 compositions)."""
    if incarnation is None:
        return name
    return f"{name}#{incarnation}"


def mint_incarnation() -> str:
    """A process-unique token recorded inside every lease this process holds."""
    return uuid.uuid4().hex[:12]


def _key(name: str) -> str:
    return f"md-worker-name:{name}"


@dataclass
class WorkerNameLock:
    """The held name lock: one autocommit connection owning one session advisory
    lock. Never part of a pool, never inside a transaction."""

    conn: psycopg.Connection
    name: str

    @classmethod
    def acquire(cls, dsn: str, name: str) -> WorkerNameLock:
        """Take the name lock or raise ``WorkerNameHeld`` naming the holder.

        The lock is session-level on a dedicated connection: it lives for the
        process lifetime and is released by disconnect (crash included), so a
        replacement with the same name starts as soon as the old one is dead.
        """
        conn = psycopg.connect(dsn, autocommit=True)
        try:
            conn.execute(
                "SELECT set_config('application_name', %s, false)",
                (f"md-worker-name-lock:{name}",),
            )
            granted = conn.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (_key(name),)
            ).fetchone()[0]
            if not granted:
                holder = "another live process"
                try:  # best-effort: name the holder's backend in the refusal
                    row = conn.execute(
                        "SELECT l.pid, coalesce(a.client_addr::text, 'local') AS addr "
                        "FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid "
                        "WHERE l.locktype = 'advisory' AND l.objsubid = 1 AND l.granted "
                        "AND (l.classid::bigint << 32 | l.objid::bigint) "
                        "= hashtextextended(%s, 0) LIMIT 1",
                        (_key(name),),
                    ).fetchone()
                    if row is not None:
                        holder = f"pid {row[0]} ({row[1]})"
                except psycopg.Error:  # pragma: no cover - diagnostics only
                    pass
                raise WorkerNameHeld(name=name, holder=holder)
            return cls(conn=conn, name=name)
        except Exception:
            conn.close()
            raise

    def check(self) -> None:
        """Prove this process still owns the name, or raise ``WorkerOwnershipLost``.

        One roundtrip on the dedicated connection: a dropped connection (the DB
        side of the fence) fails the statement, and a vanished advisory lock (a
        released lock) fails the count. Called before every new claim and every
        guarded write — a blocked handler can outlive the connection while a
        same-name replacement runs, and the old process must stop, not run on.
        """
        try:
            held = self.conn.execute(
                "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' "
                "AND objsubid = 1 AND granted AND pid = pg_backend_pid() "
                "AND (classid::bigint << 32 | objid::bigint) = hashtextextended(%s, 0)",
                (_key(self.name),),
            ).fetchone()[0]
        except psycopg.Error as error:
            raise WorkerOwnershipLost(
                f"worker name lock connection lost for {self.name!r}: {error}"
            ) from error
        if held != 1:
            raise WorkerOwnershipLost(
                f"worker name lock for {self.name!r} is no longer held by this process"
            )

    def close(self) -> None:
        """Release the name (clean shutdown)."""
        self.conn.close()


__all__ = [
    "WorkerNameHeld",
    "WorkerNameLock",
    "WorkerOwnershipLost",
    "lease_identity",
    "mint_incarnation",
]

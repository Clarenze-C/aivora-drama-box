"""G1-G4: ephemeral test clusters must not outlive their test process.

Covers the guard process and the stale reaper added to ``EphemeralPostgres``:
a SIGKILLed owner is cleaned up by its detached guard (G1), a stale owner
record is reaped by the next ``start()`` (G2), ``durable=True``/``guard=False``
write no owner record and spawn no guard (G3), and the normal ``stop()`` path
shuts the guard down and leaves nothing behind (G4).
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

import microdrama.testing.services as services
from microdrama.testing.services import (
    _GUARD_MARKER,
    EphemeralPostgres,
    _proc_start_ticks,
    find_pg_bindir,
)

pytestmark = pytest.mark.db

try:
    find_pg_bindir()
except RuntimeError:  # pragma: no cover - depends on host binaries
    pytest.skip("PostgreSQL server binaries not found", allow_module_level=True)

# The src/ directory, so child processes can import microdrama the way pytest does.
_SRC_DIR = str(Path(services.__file__).resolve().parents[2])


def _postmaster_pid(root: Path) -> int | None:
    """First line of ``data/postmaster.pid`` (the postmaster OS pid), or None."""
    try:
        return int((root / "data" / "postmaster.pid").read_text().splitlines()[0])
    except (OSError, ValueError, IndexError):
        return None


def _guard_pids(root: Path) -> list[int]:
    """PIDs of detached guard processes watching ``root`` (found via /proc)."""
    marker = _GUARD_MARKER.encode()
    root_bytes = str(root).encode()
    pids = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmdline = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if marker in cmdline and root_bytes in cmdline:
            pids.append(int(entry.name))
    return pids


def _wait_until(predicate: Callable[[], bool], timeout_s: float) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.25)
    return predicate()


_G1_CHILD_SRC = """
import json
import sys
import time

from microdrama.testing.services import EphemeralPostgres

server = EphemeralPostgres()
server.start()
assert server.root is not None
pid = int((server.root / "data" / "postmaster.pid").read_text().splitlines()[0])
print(json.dumps({"root": str(server.root), "pid": pid}), flush=True)
time.sleep(180)  # the parent SIGKILLs us long before this elapses
"""


def test_g1_sigkilled_owner_cluster_is_stopped_and_removed() -> None:
    """G1: the detached guard cleans up after a SIGKILL of the owner and its group."""
    env = {**os.environ, "PYTHONPATH": _SRC_DIR}
    child = subprocess.Popen(
        [sys.executable, "-c", _G1_CHILD_SRC],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        start_new_session=True,  # its own process group, like a killed pytest job
    )
    try:
        line = child.stdout.readline()
        if not line:
            stderr = child.stderr.read() if child.stderr is not None else ""
            pytest.fail(f"owner child died before starting its cluster:\n{stderr}")
        payload = json.loads(line)
        root = Path(payload["root"])
        pg_pid = int(payload["pid"])
        assert _postmaster_pid(root) == pg_pid

        os.killpg(child.pid, signal.SIGKILL)  # the child and its whole process group
        child.wait(timeout=10)

        def cleaned() -> bool:
            return (
                not root.exists()
                and _postmaster_pid(root) is None
                and _proc_start_ticks(pg_pid) is None
            )

        assert _wait_until(cleaned, 20.0), (
            f"cluster survived its killed owner: root={root} "
            f"still_exists={root.exists()} postmaster_pid={_postmaster_pid(root)}"
        )
    finally:
        if child.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(child.pid, signal.SIGKILL)
        with contextlib.suppress(subprocess.SubprocessError):
            child.wait(timeout=10)


def test_g2_reaper_stops_and_removes_dead_owner_cluster() -> None:
    """G2: the next ``start()`` stops a stale cluster and deletes its directory."""
    stale = EphemeralPostgres(guard=False)
    fresh: EphemeralPostgres | None = None
    try:
        stale.start()
        assert stale.root is not None
        stale_root = stale.root
        stale_pg_pid = _postmaster_pid(stale_root)
        assert stale_pg_pid is not None

        # Rewrite the owner record to a genuinely dead owner (spawned and reaped).
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        stale_root.joinpath("owner.json").write_text(
            json.dumps({"pid": dead.pid, "start": _proc_start_ticks(dead.pid) or 0})
        )

        fresh = EphemeralPostgres()
        fresh.start()  # its reaper pass must handle the stale cluster

        def reaped() -> bool:
            return (
                not stale_root.exists()
                and _postmaster_pid(stale_root) is None
                and _proc_start_ticks(stale_pg_pid) is None
            )

        assert _wait_until(reaped, 10.0), (
            f"stale cluster was not reaped: root={stale_root} still_exists={stale_root.exists()}"
        )
    finally:
        if fresh is not None:
            fresh.stop()
        stale.stop()  # no-op when the reaper already handled it


def test_g3_opt_outs_write_no_owner_record_and_spawn_no_guard() -> None:
    """G3: ``durable=True`` and ``guard=False`` get no owner.json and no guard."""
    for kwargs in ({"durable": True}, {"guard": False}):
        server = EphemeralPostgres(**kwargs)
        try:
            server.start()
            assert server.root is not None
            root = server.root
            assert not (root / "owner.json").exists(), kwargs
            assert _guard_pids(root) == [], kwargs
        finally:
            server.stop()


def test_g4_normal_stop_shuts_the_guard_down_and_cleans_tmp() -> None:
    """G4: ``start()`` then ``stop()`` leaves no guard process and nothing in /tmp."""
    server = EphemeralPostgres()
    root: Path | None = None
    try:
        server.start()
        root = server.root
        assert root is not None
        record = json.loads((root / "owner.json").read_text())
        assert record["pid"] == os.getpid()
        assert record["start"] == _proc_start_ticks(os.getpid())
        assert _guard_pids(root), "the guard must run while the cluster is up"
    finally:
        server.stop()
    assert root is not None
    assert not root.exists(), "stop() removes the auto-created root"
    assert _wait_until(lambda: not _guard_pids(root), 5.0), "guard must exit within 5s"

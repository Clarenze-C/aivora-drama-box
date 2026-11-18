"""Isolated PostgreSQL and Redis processes for tests and local exploration.

No Docker is required. Each server runs as a temporary child process bound to
127.0.0.1 on a free port, with its data directory under a private temp dir, so
it can never touch an existing AIVORA database or Redis instance.

PostgreSQL is the real server (``initdb``/``pg_ctl`` from the installed
PostgreSQL 16 binaries), so row locks, ``SELECT ... FOR UPDATE`` and
transaction isolation behave exactly as in production. Only durability knobs
(``fsync``/``synchronous_commit``/``full_page_writes``) are relaxed for speed;
they do not change locking or visibility semantics.

Auto-created clusters carry an owner record plus a detached guard process that stops and removes
the cluster if the owning test process dies uncleanly; the next ``start()`` reaps stale clusters.

``initdb`` refuses to run as root; when the current user is root the server
commands run as the ``postgres`` OS account via ``runuser``.

Environment overrides:
  MICRODRAMA_TEST_DATABASE_URL  use an existing *disposable* server instead
  MICRODRAMA_TEST_REDIS_URL     use an existing *disposable* Redis instead
  MICRODRAMA_PG_BINDIR          directory holding initdb/pg_ctl
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

PG_SUPERUSER = "microdrama"
_STATE_FILE = Path(".local/services.json")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def find_pg_bindir() -> Path:
    override = os.environ.get("MICRODRAMA_PG_BINDIR")
    candidates = [override] if override else []
    candidates += sorted(glob.glob("/usr/lib/postgresql/*/bin"), reverse=True)
    for cand in candidates:
        if cand and (Path(cand) / "initdb").exists() and (Path(cand) / "pg_ctl").exists():
            return Path(cand)
    which = shutil.which("initdb")
    if which:
        return Path(which).parent
    raise RuntimeError(
        "PostgreSQL server binaries (initdb/pg_ctl) not found. Install postgresql-16 "
        "or set MICRODRAMA_PG_BINDIR / MICRODRAMA_TEST_DATABASE_URL."
    )


def _as_pg_user(cmd: list[str]) -> list[str]:
    if os.geteuid() == 0:
        return ["runuser", "-u", "postgres", "--", *cmd]
    return cmd


_GUARD_MARKER = "microdrama-ephemeral-pg-guard"

# Source for the detached guard process (``python -c``): argv[1] is _GUARD_MARKER
# (so /proc/<pid>/cmdline scans can find it), argv[2:8] are data_dir, root, the
# owner pid, the owner's /proc start time, keep ("0"/"1") and the pg bindir.
# Every 2s: postmaster.pid gone -> a normal stop() ran, exit; owner pid dead or
# reused -> stop the server immediately and, unless keep, delete the cluster.
# It must never raise out and never write anything: exit 0, always.
_GUARD_SRC = """\
import os
import shutil
import subprocess
import sys
import time


def _start_ticks(pid):
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            raw = fh.read().decode("ascii", "replace")
        return int(raw.rsplit(")", 1)[1].split()[19])  # field 22: starttime
    except (OSError, ValueError, IndexError):
        return None


def _watch(data_dir, root, pid, start_ticks, keep, bindir):
    for _ in range(10000):  # ~5.5h of 2s checks; then give up quietly
        time.sleep(2.0)
        try:
            if not os.path.exists(os.path.join(data_dir, "postmaster.pid")):
                return 0  # a normal stop() ran
            now = _start_ticks(int(pid))
            if now is not None and now == int(start_ticks):
                continue  # the owner process is still alive
            cmd = [
                os.path.join(bindir, "pg_ctl"),
                "-D",
                data_dir,
                "-m",
                "immediate",
                "-w",
                "-t",
                "30",
                "stop",
            ]
            if os.geteuid() == 0:
                cmd = ["runuser", "-u", "postgres", "--", *cmd]
            subprocess.run(cmd, check=False, capture_output=True)
            if keep != "1":
                shutil.rmtree(root, ignore_errors=True)
            return 0
        except Exception:
            continue  # a transient error must not leave the cluster unguarded
    return 0


if __name__ == "__main__":
    try:
        _watch(*sys.argv[2:8])
    except BaseException:
        pass
    sys.exit(0)
"""


def _proc_start_ticks(pid: int) -> int | None:
    """Field 22 of ``/proc/<pid>/stat`` (start time in clock ticks), or None if gone."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_bytes().decode("ascii", "replace")
        return int(stat.rsplit(")", 1)[1].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def _owner_is_alive(record: dict[str, object]) -> bool:
    """True when the recorded pid is running AND is the same process (start matches)."""
    try:
        pid = int(record["pid"])
        start = int(record["start"])
    except (KeyError, TypeError, ValueError):
        return False
    return _proc_start_ticks(pid) == start


def _reap_stale_clusters(bindir: Path) -> None:
    """Stop and delete leftover auto-created clusters whose owner process is gone.

    Only directories carrying an ``owner.json`` are considered - pre-fix dirs and
    foreign clusters are skipped - and a live owner's cluster is never touched.
    Per-directory errors are swallowed: the reaper must not break ``start()``.
    """
    for root in Path(tempfile.gettempdir()).glob("microdrama-pg-*"):
        try:
            owner_path = root / "owner.json"
            if not owner_path.is_file():
                continue
            record = json.loads(owner_path.read_text())
            if not isinstance(record, dict) or _owner_is_alive(record):
                continue
            data_dir = root / "data"
            if (data_dir / "postmaster.pid").exists():
                subprocess.run(
                    _as_pg_user(
                        [
                            str(bindir / "pg_ctl"),
                            "-D",
                            str(data_dir),
                            "-m",
                            "immediate",
                            "-w",
                            "-t",
                            "30",
                            "stop",
                        ]
                    ),
                    check=False,
                    capture_output=True,
                )
            shutil.rmtree(root, ignore_errors=True)
        except Exception:
            continue


def postgres_server_opts(*, durable: bool = False) -> str:
    """The pg_ctl server options string for a cluster.

    T045-FIX B-S8: ``durable=True`` (the canary database) turns fsync,
    synchronous_commit and full_page_writes ON - the reservation committed before a
    Pod create must survive a crash while the Pod exists and bills. Test fixtures
    keep the fast throwaway settings.
    """
    durability = (
        "-c fsync=on -c synchronous_commit=on -c full_page_writes=on"
        if durable
        else "-c fsync=off -c synchronous_commit=off -c full_page_writes=off"
    )
    return (
        f"-p {{port}} -k {{root}} -c listen_addresses=127.0.0.1 {durability} -c max_connections=200"
    )


@dataclass
class EphemeralPostgres:
    """A throwaway PostgreSQL cluster. ``start()`` returns a superuser DSN."""

    port: int = field(default_factory=free_port)
    root: Path | None = None
    keep: bool = False
    durable: bool = False
    guard: bool = True
    _started: bool = False

    @property
    def data_dir(self) -> Path:
        assert self.root is not None
        return self.root / "data"

    @property
    def dsn(self) -> str:
        return f"postgresql://{PG_SUPERUSER}@127.0.0.1:{self.port}/postgres"

    def start(self) -> str:
        bindir = find_pg_bindir()
        auto_root = self.root is None
        if auto_root:
            # Stale reaper: clean up clusters abandoned by killed owners first.
            _reap_stale_clusters(bindir)
            self.root = Path(tempfile.mkdtemp(prefix="microdrama-pg-"))
        self.root.mkdir(parents=True, exist_ok=True)
        if os.geteuid() == 0:
            pg = pwd.getpwnam("postgres")
            os.chown(self.root, pg.pw_uid, pg.pw_gid)
        os.chmod(self.root, 0o700)
        if not (self.data_dir / "PG_VERSION").exists():
            subprocess.run(
                _as_pg_user(
                    [
                        str(bindir / "initdb"),
                        "-D",
                        str(self.data_dir),
                        "-U",
                        PG_SUPERUSER,
                        "-A",
                        "trust",
                        "-E",
                        "UTF8",
                        "--no-locale",
                        "--no-sync",
                    ]
                ),
                check=True,
                capture_output=True,
            )
        opts = postgres_server_opts(durable=self.durable).format(port=self.port, root=self.root)
        subprocess.run(
            _as_pg_user(
                [
                    str(bindir / "pg_ctl"),
                    "-D",
                    str(self.data_dir),
                    "-o",
                    opts,
                    "-l",
                    str(self.root / "server.log"),
                    "-w",
                    "-t",
                    "60",
                    "start",
                ]
            ),
            check=True,
            capture_output=True,
        )
        self._started = True
        if auto_root and self.guard and not self.durable:
            start_ticks = _proc_start_ticks(os.getpid())
            if start_ticks is not None:
                self._write_owner_record(start_ticks)
                self._spawn_guard(bindir, start_ticks)
        return self.dsn

    def _write_owner_record(self, start_ticks: int) -> None:
        """Mark this process as the cluster owner, for the stale reaper."""
        assert self.root is not None
        record = {"pid": os.getpid(), "start": start_ticks}
        try:
            (self.root / "owner.json").write_text(json.dumps(record))
        except OSError:
            pass  # a missing record only costs the reaper coverage, not the cluster

    def _spawn_guard(self, bindir: Path, start_ticks: int) -> None:
        """Detach a watcher that stops + removes this cluster if this process dies."""
        assert self.root is not None
        subprocess.Popen(
            [
                sys.executable,
                "-c",
                _GUARD_SRC,
                _GUARD_MARKER,
                str(self.data_dir),
                str(self.root),
                str(os.getpid()),
                str(start_ticks),
                "1" if self.keep else "0",
                str(bindir),
            ],
            start_new_session=True,  # survives a SIGKILL of this process group
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )

    def stop(self) -> None:
        if self.root is None:
            return
        if self._started or (self.data_dir / "postmaster.pid").exists():
            bindir = find_pg_bindir()
            subprocess.run(
                _as_pg_user(
                    [str(bindir / "pg_ctl"), "-D", str(self.data_dir), "-m", "fast", "-w", "stop"]
                ),
                check=False,
                capture_output=True,
            )
            self._started = False
        if not self.keep:
            shutil.rmtree(self.root, ignore_errors=True)


@dataclass
class EphemeralRedis:
    """A throwaway Redis server with persistence disabled."""

    port: int = field(default_factory=free_port)
    root: Path | None = None
    keep: bool = False
    _proc: subprocess.Popen[bytes] | None = None

    @property
    def url(self) -> str:
        return f"redis://127.0.0.1:{self.port}/0"

    def start(self) -> str:
        binary = shutil.which("redis-server")
        if binary is None:
            raise RuntimeError(
                "redis-server not found; install redis or set MICRODRAMA_TEST_REDIS_URL"
            )
        if self.root is None:
            self.root = Path(tempfile.mkdtemp(prefix="microdrama-redis-"))
        self._proc = subprocess.Popen(
            [
                binary,
                "--port",
                str(self.port),
                "--bind",
                "127.0.0.1",
                "--save",
                "",
                "--appendonly",
                "no",
                "--dir",
                str(self.root),
                "--protected-mode",
                "yes",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            with (
                contextlib.suppress(OSError),
                socket.create_connection(("127.0.0.1", self.port), 0.2),
            ):
                return self.url
            if self._proc.poll() is not None:
                raise RuntimeError("redis-server exited during startup")
            time.sleep(0.05)
        raise RuntimeError("redis-server did not start within 15s")

    def stop(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        if self.root is not None and not self.keep:
            shutil.rmtree(self.root, ignore_errors=True)


def _cli(argv: list[str] | None = None) -> int:
    """``python -m microdrama.testing.services up|down`` for manual exploration."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=["up", "down"])
    args = parser.parse_args(argv)
    state_path = _STATE_FILE.resolve()
    if args.action == "up":
        if state_path.exists():
            print(f"already running: {state_path.read_text()}")
            return 0
        local = state_path.parent
        local.mkdir(parents=True, exist_ok=True)
        pg = EphemeralPostgres(root=local / "pg", keep=True, guard=False)
        rd = EphemeralRedis(root=local / "redis", keep=True)
        dsn = pg.start()
        url = rd.start()
        assert rd._proc is not None
        state = {
            "database_url": dsn,
            "redis_url": url,
            "pg_root": str(pg.root),
            "redis_pid": rd._proc.pid,
        }
        state_path.write_text(json.dumps(state, indent=2))
        print(json.dumps(state, indent=2))
        print("export MICRODRAMA_TEST_DATABASE_URL=" + dsn)
        print("export MICRODRAMA_TEST_REDIS_URL=" + url)
        return 0
    if not state_path.exists():
        print("not running")
        return 0
    state = json.loads(state_path.read_text())
    pg = EphemeralPostgres(root=Path(state["pg_root"]), keep=True)
    pg._started = True
    pg.stop()
    with contextlib.suppress(ProcessLookupError):
        os.kill(int(state["redis_pid"]), 15)
    state_path.unlink()
    print("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())

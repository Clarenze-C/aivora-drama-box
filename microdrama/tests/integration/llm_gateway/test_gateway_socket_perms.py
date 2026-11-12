"""Socket permissions from a real unprivileged UID/GID (§4.1; A0-11).

A temporary group is created only for the test run and removed afterwards; the
client runs via ``setpriv`` as UID 10001 with and without that group. Production
paths (``/run/dramabox-llm``, group 64010) are never touched. The test's own
temporary tree must be world-traversable so UID 10001 can reach the socket
directory, whose 0750 root:<test group> mode is exactly the production design.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest
from gw_helpers import SYSTEM_PYTHON, requires_systemd

pytestmark = requires_systemd

CLIENT_SRC = Path(__file__).resolve().parent / "unprivileged_client.py"


def _make_traversable(path: Path) -> None:
    """chmod 0755 up the basetemp tree (stopping at /tmp) so UID 10001 can traverse."""
    current = path.resolve()
    while current != Path("/tmp") and current != Path("/"):
        try:
            os.chmod(current, 0o755)
        except OSError:
            pass
        current = current.parent


@pytest.fixture()
def test_group():
    """A GID that exists only for this test run."""
    name = f"dramabox-llm-test-{uuid.uuid4().hex[:8]}"
    subprocess.run(["/usr/sbin/groupadd", name], capture_output=True, timeout=30, check=True)
    try:
        proc = subprocess.run(
            ["getent", "group", name], capture_output=True, text=True, timeout=10, check=True
        )
        yield int(proc.stdout.strip().split(":")[2])
    finally:
        subprocess.run(["/usr/sbin/groupdel", name], capture_output=True, timeout=30, check=False)


def _client(tmp_path: Path) -> str:
    client = tmp_path / "client.py"
    shutil.copyfile(CLIENT_SRC, client)
    client.chmod(0o755)
    _make_traversable(tmp_path)
    return str(client)


def _setpriv_client(gid: int, socket_path: str, client: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "/usr/bin/setpriv",
            "--reuid",
            "10001",
            "--regid",
            str(gid),
            "--clear-groups",
            SYSTEM_PYTHON,
            client,
            socket_path,
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_uid_10001_with_the_group_connects_and_without_it_is_denied(
    gateway_factory, tmp_path, test_group
):
    socket_dir = tmp_path / "sock"
    socket_dir.mkdir(parents=True, exist_ok=True)
    gateway_factory("--socket-dir-gid", str(test_group), socket_dir=socket_dir)
    socket_path = str(socket_dir / "gw.sock")
    client = _client(tmp_path)

    # with the supplemental group (the container's group_add): connect succeeds
    allowed = _setpriv_client(test_group, socket_path, client)
    assert allowed.returncode == 0, allowed.stderr
    assert allowed.stdout.strip() == "200"

    # without it (a foreign GID): directory traversal/socket permission denies
    denied = _setpriv_client(0, socket_path, client)
    assert denied.returncode != 0
    assert "Permission denied" in denied.stderr


def test_a_client_reconnects_after_a_gateway_restart(gateway_factory, tmp_path, test_group):
    socket_dir = tmp_path / "sock"
    socket_dir.mkdir(parents=True, exist_ok=True)
    first = gateway_factory("--socket-dir-gid", str(test_group), socket_dir=socket_dir)
    socket_path = str(socket_dir / "gw.sock")
    client = _client(tmp_path)

    before = _setpriv_client(test_group, socket_path, client)
    assert before.returncode == 0 and before.stdout.strip() == "200"

    first.stop()  # a clean stop: the socket file is unlinked
    gateway_factory("--socket-dir-gid", str(test_group), socket_dir=socket_dir)
    # established connections did not survive; a fresh connect works immediately
    after = _setpriv_client(test_group, socket_path, client)
    assert after.returncode == 0, after.stderr
    assert after.stdout.strip() == "200"

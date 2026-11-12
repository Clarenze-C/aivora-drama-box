"""The unprivileged gateway client run under ``setpriv`` (A0-11).

Usage: ``unprivileged_client.py <socket-path>`` — prints the HTTP status of
``GET /v1/health`` on stdout and exits 0, or fails with the socket error.
"""

from __future__ import annotations

import http.client
import socket
import sys


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("localhost")
        self.unix_path = path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(10)
        sock.connect(self.unix_path)
        self.sock = sock


def main() -> int:
    conn = UnixHTTP(sys.argv[1])
    conn.request("GET", "/v1/health")
    response = conn.getresponse()
    response.read()
    print(response.status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

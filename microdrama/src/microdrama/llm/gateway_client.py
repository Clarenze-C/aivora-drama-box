"""The worker-side client for ``dramabox-llm-gateway`` (A0 spec §4.2, §5.1).

HTTP over the gateway's Unix socket (5 s connect, 10 s read). The one contract
that matters for correctness is the transport failure split (§5.1):

- ``GatewayTransportError.not_sent`` is True for connect-level failures (the
  socket is absent or refused) — the request provably never reached the gateway,
  so the step may record ``NOT_FOUND`` with transport evidence;
- every other transport failure (a timeout or a broken response after the
  request may have been sent) is ambiguous: the caller must do the bounded GET
  before deciding anything.
"""

from __future__ import annotations

import http.client
import json
import socket
from typing import Any

CONNECT_TIMEOUT_S = 5.0
READ_TIMEOUT_S = 10.0


class GatewayTransportError(Exception):
    """The gateway could not be reached. ``not_sent``: the request provably wasn't."""

    def __init__(self, detail: str, *, not_sent: bool) -> None:
        super().__init__(detail)
        self.not_sent = not_sent


class GatewayApiError(Exception):
    """The gateway answered with an HTTP error (4xx/5xx)."""

    def __init__(self, status: int, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


class LlmGatewayClient:
    """A minimal stdlib HTTP client for the gateway's v1 API over its Unix socket."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path

    # -- plumbing ---------------------------------------------------------------------------

    def _request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        connection = http.client.HTTPConnection("localhost", timeout=READ_TIMEOUT_S)
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(CONNECT_TIMEOUT_S)
            try:
                sock.connect(self.socket_path)
            except (FileNotFoundError, ConnectionRefusedError, PermissionError) as exc:
                raise GatewayTransportError(
                    f"gateway socket unreachable: {exc}", not_sent=True
                ) from exc
            except OSError as exc:  # anything else at connect level is still pre-send
                raise GatewayTransportError(
                    f"gateway socket connect failed: {exc}", not_sent=True
                ) from exc
            connection.sock = sock
            payload = (
                json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
                if body is not None
                else None
            )
            headers = {"Content-Type": "application/json"} if payload else {}
            try:
                connection.request(method, path, body=payload, headers=headers)
                response = connection.getresponse()
                raw = response.read()
            except (OSError, http.client.HTTPException) as exc:
                # the request may already have been sent: ambiguous, never "not sent"
                raise GatewayTransportError(
                    f"gateway request failed after send: {exc}", not_sent=False
                ) from exc
            parsed: dict[str, Any] = json.loads(raw) if raw else {}
            if response.status >= 400:
                raise GatewayApiError(
                    response.status,
                    str(parsed.get("error", "HTTP_ERROR")),
                    str(parsed.get("detail", "")),
                )
            return parsed
        finally:
            connection.close()

    def __repr__(self) -> str:  # pragma: no cover - diagnostics only
        return f"LlmGatewayClient(socket_path={self.socket_path!r})"

    # -- API (§4.2) -------------------------------------------------------------------------

    def accept(self, invocation_id: str, request_text: str) -> dict[str, Any]:
        """POST /v1/invocations. Idempotent for the same id + hash; 409 on a hash
        conflict; 409 PRUNED_TOMBSTONE after retention."""
        return self._request(
            "POST",
            "/v1/invocations",
            {"invocation_id": invocation_id, "request_text": request_text},
        )

    def readmit(self, invocation_id: str, expected_prior_attempt: int) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/invocations/{invocation_id}/readmit",
            {"expected_prior_attempt": expected_prior_attempt},
        )

    def get_status(self, invocation_id: str) -> dict[str, Any] | None:
        """GET /v1/invocations/{id}; None on 404 (never accepted / pruned)."""
        try:
            return self._request("GET", f"/v1/invocations/{invocation_id}")
        except GatewayApiError as exc:
            if exc.status == 404:
                return None
            raise

    def cancel(self, invocation_id: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/invocations/{invocation_id}/cancel", {})

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/v1/health")


__all__ = ["GatewayApiError", "GatewayTransportError", "LlmGatewayClient"]

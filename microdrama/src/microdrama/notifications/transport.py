"""Transports for the notification sender (A6a; spec §8.2–8.3).

A transport sends one rendered message and classifies the result exactly as the
outcome table demands: ``ok:true`` + ``message_id`` → DELIVERED; 429 with
``retry_after`` → NOT_SENT; any other 4xx → FAILED_PERMANENT; 5xx, timeout,
malformed → AMBIGUOUS. The fake transport is the default everywhere offline; the
live Telegram transport (P5) needs the public-effect switch and is the only code
that ever touches the token.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

OutcomeKind = Literal["DELIVERED", "NOT_SENT", "FAILED_PERMANENT", "AMBIGUOUS"]


@dataclass(frozen=True)
class SendOutcome:
    """One classified transport result (spec §8.3's table, one row).

    ``consumes_attempt`` is False only for a refusal that never reached the
    provider (e.g. the composition's qualification gate, production.py's
    ``QualifiedTransport``): the sender records the attempt NOT_SENT — the
    truthful "nothing was sent" — but restores the intent's delivery budget,
    so a refusal held for hours never reaches ATTEMPTS_EXHAUSTED.
    """

    kind: OutcomeKind
    message_id: int | None = None
    retry_after_seconds: int | None = None
    error_kind: str | None = None
    error_detail: str | None = None
    consumes_attempt: bool = True


#: A delivered message id, for scripted fakes that want stable identities.
def delivered(message_id: int) -> SendOutcome:
    return SendOutcome(kind="DELIVERED", message_id=message_id)


def rate_limited(retry_after_seconds: int) -> SendOutcome:
    return SendOutcome(
        kind="NOT_SENT", retry_after_seconds=retry_after_seconds, error_kind="RATE_LIMITED"
    )


def permanent_4xx(detail: str = "400 Bad Request") -> SendOutcome:
    return SendOutcome(kind="FAILED_PERMANENT", error_kind="HTTP_4XX", error_detail=detail)


def ambiguous(error_kind: str, detail: str | None = None) -> SendOutcome:
    return SendOutcome(kind="AMBIGUOUS", error_kind=error_kind, error_detail=detail)


@dataclass(frozen=True)
class SentMessage:
    """What the transport was asked to send (the audit record fakes keep)."""

    text: str
    deep_link: str
    possible_duplicate: bool = False


class FakeTelegramTransport:
    """The offline default: scripted outcomes, recorded sends, crash injection.

    ``script`` yields one :class:`SendOutcome` per send, in order (an exhausted
    script repeats its last outcome). ``on_send`` runs before the outcome is
    returned — raising a ``BaseException`` there simulates a process death between
    the send and the outcome persistence, the A-T13 boundary.
    """

    def __init__(
        self,
        script: Sequence[SendOutcome] | Callable[[], SendOutcome] | None = None,
        *,
        on_send: Callable[[SentMessage], None] | None = None,
    ) -> None:
        self._iterator: Iterator[SendOutcome] = (
            iter(script) if isinstance(script, Sequence) else None
        )
        self._callable = script if callable(script) and not isinstance(script, Sequence) else None
        self._last: SendOutcome | None = None
        self._on_send = on_send
        self.sent: list[SentMessage] = []

    @property
    def send_count(self) -> int:
        return len(self.sent)

    def send(self, text: str, deep_link: str, *, possible_duplicate: bool = False) -> SendOutcome:
        record = SentMessage(text=text, deep_link=deep_link, possible_duplicate=possible_duplicate)
        self.sent.append(record)
        if self._on_send is not None:
            self._on_send(record)  # may raise BaseException: the crash-injection point
        if self._iterator is not None:
            try:
                self._last = next(self._iterator)
            except StopIteration:
                pass
        elif self._callable is not None:
            self._last = self._callable()
        return self._last if self._last is not None else delivered(1)


class TelegramTransport:
    """The live transport (P5; spec §8.5): plain ``sendMessage``, 10 s timeout.

    Constructed only through :func:`build_transport`, which requires the
    public-effect switch — so OFFLINE_MOCK can never reach this class. The token
    appears in exactly one place (the request URL) and is scrubbed from every
    error string this class can produce; nothing is logged. The request carries
    text only: no ``reply_markup``, no keyboard, no callback — an approval action
    through Telegram is structurally impossible.
    """

    def __init__(self, credentials: Any, *, send_timeout_s: int = 10) -> None:
        # credentials: BotCredentials — untyped to keep the secret out of traces
        self._credentials = credentials
        self._timeout = send_timeout_s

    def _url(self) -> str:
        return f"https://api.telegram.org/bot{self._credentials.token}/sendMessage"

    def wire_body(self, text: str, deep_link: str) -> dict[str, object]:
        """The exact sendMessage JSON: chat, text, no preview — and nothing else.

        No ``reply_markup`` key can ever appear here: an approval affordance
        through Telegram is structurally impossible through this transport.
        """
        wire_text = text if text.endswith(deep_link) else f"{text}\n{deep_link}"
        return {
            "chat_id": self._credentials.chat_id,
            "text": wire_text,
            "link_preview_options": {"is_disabled": True},
        }

    def send(self, text: str, deep_link: str, *, possible_duplicate: bool = False) -> SendOutcome:
        del possible_duplicate  # the flag is audit-side; the wire request is identical
        import json
        from urllib.error import HTTPError, URLError
        from urllib.request import Request, urlopen

        body = json.dumps(self.wire_body(text, deep_link)).encode()
        request = Request(self._url(), data=body, headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:200]
            except OSError:
                detail = ""
            if exc.code == 429:
                retry_after = None
                try:
                    retry_after = int(json.loads(detail)["parameters"]["retry_after"])
                except (ValueError, KeyError, TypeError):
                    pass
                if retry_after is None:
                    return ambiguous("RATE_LIMITED_UNPARSEABLE")
                return rate_limited(retry_after)
            if 400 <= exc.code < 500:
                return permanent_4xx(f"{exc.code} {detail or ''}".strip())
            return ambiguous("HTTP_5XX", f"{exc.code}")
        except TimeoutError:
            return SendOutcome(kind="AMBIGUOUS", error_kind="TIMEOUT")
        except (URLError, OSError) as exc:
            reason = getattr(exc, "reason", None) or exc
            return ambiguous("TRANSPORT_ERROR", type(reason).__name__)
        except ValueError:
            return ambiguous("MALFORMED", "response was not JSON")
        message_id = None
        try:
            result = payload.get("result") or {}
            message_id = int(result.get("message_id"))
        except (TypeError, ValueError, AttributeError):
            return ambiguous("MALFORMED", "no message_id in the response")
        if payload.get("ok") is not True:
            # C10 (#476d): success requires boolean true — a truthy non-boolean
            # ("ok": "false") with a message_id is malformed, never DELIVERED
            return ambiguous("MALFORMED", "ok was not true")
        return delivered(message_id)


def build_transport(settings: Any) -> Any:
    """The transport factory: fake by default; live needs the public-effect switch.

    Re-checks the switch the Settings validator already enforces, so an
    unvalidated construction path can never reach the network either.
    """
    if getattr(settings, "notification_transport", "fake") != "telegram":
        return FakeTelegramTransport()
    from microdrama.contracts.enums import EffectKind

    settings.require_effect(EffectKind.PUBLIC_ACTION, what="telegram sendMessage")
    from microdrama.notifications.credentials import load_bot_credentials

    credentials = load_bot_credentials(
        settings.notification_token_path, settings.notification_chat_id_path
    )
    return TelegramTransport(credentials, send_timeout_s=settings.notification_send_timeout_s)

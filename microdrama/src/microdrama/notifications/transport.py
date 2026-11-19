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
from typing import Literal

OutcomeKind = Literal["DELIVERED", "NOT_SENT", "FAILED_PERMANENT", "AMBIGUOUS"]


@dataclass(frozen=True)
class SendOutcome:
    """One classified transport result (spec §8.3's table, one row)."""

    kind: OutcomeKind
    message_id: int | None = None
    retry_after_seconds: int | None = None
    error_kind: str | None = None
    error_detail: str | None = None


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

"""FILE credentials for the Dramabox Bot (A6a §7; DECISIONS, 11 Nov; SPEC-v3 §19.1 N2).

The token and the chat ID are read from disk at runtime — never from the
environment, never committed, never logged and never included in an error
message. A missing or malformed file is a **named startup error** carrying the
path (and nothing else), so an operator sees exactly what to fix. Loading happens
only when the live transport is selected; the fake default never reads them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

#: DECISIONS, 11 Nov: the two FILE credential paths (0600, root-only).
DEFAULT_TOKEN_PATH = Path("/root/.secrets/drama-box/dramabox-bot.token")
DEFAULT_CHAT_ID_PATH = Path("/root/.secrets/drama-box/dramabox-bot.chat_id")


class NotificationCredentialsError(RuntimeError):
    """A named startup error: which file, what is wrong — never any secret."""


@dataclass(frozen=True)
class BotCredentials:
    """The live transport's identity. Never printed, never logged, never hashed."""

    token: str
    chat_id: str


def _read_secret_file(path: Path, *, what: str) -> str:
    try:
        body = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise NotificationCredentialsError(
            f"the Dramabox Bot {what} file is missing: {path} "
            "(create it 0600 root-only; see DECISIONS, 11 Nov)"
        ) from exc
    except OSError as exc:
        # deliberately without the exception text: it could echo file content
        raise NotificationCredentialsError(
            f"the Dramabox Bot {what} file at {path} is unreadable (mode/ownership?)"
        ) from exc
    value = body.strip()
    if not value or any(ch.isspace() for ch in value):
        raise NotificationCredentialsError(
            f"the Dramabox Bot {what} file at {path} must hold exactly one line"
        )
    return value


def load_bot_credentials(
    token_path: Path = DEFAULT_TOKEN_PATH, chat_id_path: Path = DEFAULT_CHAT_ID_PATH
) -> BotCredentials:
    """Read both credential files; a named error names the offending path only."""
    return BotCredentials(
        token=_read_secret_file(Path(token_path), what="token"),
        chat_id=_read_secret_file(Path(chat_id_path), what="chat ID"),
    )

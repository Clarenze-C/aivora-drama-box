"""The Dramabox Bot delivery chain (A6a; spec §8): fan-out handler, sender, transport.

Send-only: no webhook, no ``getUpdates``, no command handling — a reply to the bot
reaches nothing. The token and chat ID are FILE credentials read at runtime only
(DECISIONS, 11 Nov); the fake transport is the default and a live send needs the
public-effect switch (spec §8.5).
"""

from __future__ import annotations

from microdrama.notifications.handler import DramaboxBotHandler

__all__ = [
    "DramaboxBotHandler",
]

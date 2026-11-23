"""The B1 LLM prompt registry mechanics (PB-6; B1 §2.5, B1-12).

Asset-independent, own storage (``v3_llm_prompts``); the V2 render
``PromptManifest`` and the V2 storage stay unchanged (O-B6). **No prompt texts
live here** — each prompt is a module constant in its owning package
(``story_v3/prompts_*.py``, B2-B5); the ``owner_package`` CHECK admits only
those packages.

Canonical encoding and hash calculation are defined once, here: UTF-8, Unicode
NFC, ``\\n`` line endings — and ``text_sha256`` is always the **calculated**
SHA-256 of that encoding. No caller ever hands the registry a hash, and no
constant carries a hand-written one (B1-12).
"""

from __future__ import annotations

import hashlib
import unicodedata

from microdrama.contracts.errors import Conflict, NotFound
from microdrama.persistence.db import Tx

_OWNER_PACKAGES = ("B2", "B3", "B4", "B5")


def canonical_prompt_text(text: str) -> str:
    """The registry's one canonical form: NFC, ``\\n`` line endings."""
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))


def prompt_text_sha256(canonical_text: str) -> str:
    """The calculated hash over the canonical encoding (UTF-8)."""
    return hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()


def register_prompt(
    tx: Tx,
    *,
    prompt_id: str,
    version: int,
    canonical_text: str,
    owner_package: str,
) -> str:
    """Idempotent registration; returns the calculated ``text_sha256``.

    ``INSERT ... ON CONFLICT (prompt_id, version) DO NOTHING``, then a full-row
    byte-compare of the **complete immutable registration** — canonical text,
    ``text_sha256``, ``owner_package`` — against the conflicting row. Any
    difference is a ``Conflict``: a prompt never silently changes meaning; a
    change is ``version + 1``."""
    if owner_package not in _OWNER_PACKAGES:
        raise Conflict(
            "owner_package must be one of B2/B3/B4/B5 (B1 ships no prompt texts)",
            owner_package=owner_package,
        )
    canonical = canonical_prompt_text(canonical_text)
    if not canonical:
        raise Conflict("canonical prompt text must be non-empty")
    text_sha256 = prompt_text_sha256(canonical)
    tx.execute(
        "INSERT INTO v3_llm_prompts (prompt_id, version, canonical_text, text_sha256, "
        "owner_package) VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT (prompt_id, version) DO NOTHING",
        (prompt_id, version, canonical, text_sha256, owner_package),
    )
    stored = tx.fetchone(
        "SELECT canonical_text, text_sha256, owner_package FROM v3_llm_prompts "
        "WHERE prompt_id = %s AND version = %s",
        (prompt_id, version),
    )
    assert stored is not None
    if (
        stored["canonical_text"] != canonical
        or stored["text_sha256"] != text_sha256
        or stored["owner_package"] != owner_package
    ):
        raise Conflict(
            "prompt registration conflicts with the immutable registered row; "
            "a change is version + 1",
            prompt_id=prompt_id,
            version=version,
        )
    return text_sha256


def resolve_prompt(tx: Tx, prompt_id: str, version: int) -> tuple[str, str]:
    """``(canonical_text, text_sha256)`` **by the pinned version** — never a
    latest pointer — re-verifying text/hash agreement on every read (the hash
    is recomputed over the stored canonical text; a mismatch refuses)."""
    row = tx.fetchone(
        "SELECT canonical_text, text_sha256 FROM v3_llm_prompts "
        "WHERE prompt_id = %s AND version = %s",
        (prompt_id, version),
    )
    if row is None:
        raise NotFound(
            "no registered prompt at the pinned version",
            prompt_id=prompt_id,
            version=version,
        )
    if prompt_text_sha256(row["canonical_text"]) != row["text_sha256"]:
        raise Conflict(
            "stored prompt text does not match its registered hash",
            prompt_id=prompt_id,
            version=version,
        )
    return row["canonical_text"], row["text_sha256"]

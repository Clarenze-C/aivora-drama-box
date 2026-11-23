"""B1 §2.5 (prepares B-T6's prompt_ref clause): the prompt registry mechanics.

Canonical encoding (UTF-8, NFC, ``\\n``) is defined once; ``text_sha256`` is
always the CALCULATED SHA-256 of that encoding (B1-12 — no constant carries a
hand-written hash, and no caller hands the registry one). Registration is
idempotent with a full-row byte-compare refusal; ``resolve_prompt`` resolves by
the pinned version and re-verifies text/hash agreement on every read.
"""

from __future__ import annotations

import unicodedata

import pytest

from microdrama.contracts.errors import Conflict, NotFound
from microdrama.persistence.db import Database
from microdrama.story_v3.prompts import (
    canonical_prompt_text,
    prompt_text_sha256,
    register_prompt,
    resolve_prompt,
)

pytestmark = pytest.mark.db

TEXT = "แนวคิด: {idea_line}\nความยาว: {requested_episode_count} ตอน"


def test_canonical_encoding_is_nfc_with_lf_endings() -> None:
    decomposed = "แนวคิดุ่"  # a decomposed Thai vowel pair
    assert canonical_prompt_text(decomposed) == unicodedata.normalize("NFC", decomposed)
    assert canonical_prompt_text("a\r\nb\r c\n\nd") == "a\nb\n c\n\nd"
    # the hash is over the canonical UTF-8 bytes, calculated — never stored input
    assert prompt_text_sha256("x") != prompt_text_sha256("x́")


def test_register_is_idempotent_and_calculates_the_hash(db: Database) -> None:
    with db.transaction() as tx:
        digest = register_prompt(
            tx, prompt_id="b2.proposal", version=1, canonical_text=TEXT, owner_package="B2"
        )
    assert digest == prompt_text_sha256(canonical_prompt_text(TEXT))

    with db.transaction() as tx:  # identical replay is quiet
        again = register_prompt(
            tx, prompt_id="b2.proposal", version=1, canonical_text=TEXT, owner_package="B2"
        )
    assert again == digest


def test_register_refuses_any_drift_on_the_pinned_version(db: Database) -> None:
    with db.transaction() as tx:
        register_prompt(
            tx, prompt_id="b2.proposal", version=1, canonical_text=TEXT, owner_package="B2"
        )
    for change in (
        {"canonical_text": TEXT + " changed"},  # a change is version + 1
        {"owner_package": "B3"},  # provenance is part of the registration
    ):
        with pytest.raises(Conflict, match="version \\+ 1"):
            with db.transaction() as tx:
                register_prompt(
                    tx, prompt_id="b2.proposal", version=1, owner_package="B2", **change
                )
    with pytest.raises(Conflict, match="B2/B3/B4/B5"):
        with db.transaction() as tx:  # B1 ships no prompt texts
            register_prompt(
                tx,
                prompt_id="b1.nothing",
                version=1,
                canonical_text=TEXT,
                owner_package="B1",
            )


def test_resolve_is_pinned_to_the_exact_version(db: Database) -> None:
    with db.transaction() as tx:
        register_prompt(
            tx, prompt_id="b2.proposal", version=1, canonical_text=TEXT, owner_package="B2"
        )
        register_prompt(
            tx,
            prompt_id="b2.proposal",
            version=2,
            canonical_text=TEXT + "\nrev 2",
            owner_package="B2",
        )
    with db.transaction(readonly=True) as tx:
        text, digest = resolve_prompt(tx, "b2.proposal", 1)
        assert text == canonical_prompt_text(TEXT)
        assert digest == prompt_text_sha256(canonical_prompt_text(TEXT))
        text2, digest2 = resolve_prompt(tx, "b2.proposal", 2)
        assert text2.endswith("rev 2") and digest2 != digest
    with pytest.raises(NotFound):
        with db.transaction(readonly=True) as tx:  # never a latest pointer
            resolve_prompt(tx, "b2.proposal", 3)


def test_resolve_reverifies_text_hash_agreement_on_every_read(db: Database) -> None:
    with db.transaction() as tx:
        register_prompt(
            tx, prompt_id="b2.proposal", version=1, canonical_text=TEXT, owner_package="B2"
        )
    # the corruption vector: a direct-SQL insert of a row whose stored hash
    # does not match its text (UPDATE/DELETE are refused by the DDL)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO v3_llm_prompts (prompt_id, version, canonical_text, text_sha256, "
            "owner_package) VALUES ('b2.proposal', 2, %s, %s, 'B2')",
            (TEXT, "0" * 64),
        )
    with pytest.raises(Conflict, match="does not match"):
        with db.transaction(readonly=True) as tx:
            resolve_prompt(tx, "b2.proposal", 2)

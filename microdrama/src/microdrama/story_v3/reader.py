"""The compatibility reader (B1 §4; C-M10's version-aware half).

``read_episode_story(tx, episode_id)`` returns the version-tagged view —
``V1(EpisodePlan, Script)``, ``V2(EpisodePack)`` or ``V3(EpisodePackV3)`` —
selected through ``episodes.season_id → seasons.workflow_version`` (A1 0028),
whose enforced vocabulary is exactly ``v1``/``v3``: there is no ``v2`` workflow —
historical V2 packs are the legacy partition under ``v1`` seasons (B1-4).

Each payload validates under **its own** schema version and hash rules, and a
corrupt **selected** record fails (``Conflict``/``NotFound``) — never a
fallback to the other variant. The reader itself is version-aware by contract;
the ``WORKFLOW_MISMATCH`` consumer guards live at the §4 entry sites, not here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import ValidationError

from microdrama.contracts.errors import Conflict, NotFound
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.season import EpisodePlan, Script
from microdrama.contracts.v2 import EpisodePack
from microdrama.contracts.v3_story import EpisodePackV3, verify_v3_record_hash
from microdrama.persistence.db import Tx


@dataclass(frozen=True)
class EpisodeStoryView:
    """The version-tagged story of one episode — exactly one arm is set."""

    version: Literal["v1", "v2", "v3"]
    plan: EpisodePlan | None = None  # v1
    script: Script | None = None  # v1 (None until scripted)
    pack: EpisodePack | None = None  # v2 — the qualifying V2 pack
    pack_v3: EpisodePackV3 | None = None  # v3


def read_episode_story(tx: Tx, episode_id: UUID) -> EpisodeStoryView:
    episode = tx.fetchone(
        "SELECT e.season_id, e.episode_number, e.plan, e.current_script_id, "
        "s.workflow_version FROM episodes e JOIN seasons s ON s.id = e.season_id "
        "WHERE e.id = %s",
        (episode_id,),
    )
    if episode is None:
        raise NotFound("episode does not exist", episode_id=str(episode_id))
    if episode["workflow_version"] == "v3":
        return _read_v3(
            tx, episode_id, UUID(str(episode["season_id"])), int(episode["episode_number"])
        )
    return _read_v1(tx, episode_id, episode)


# --- the v3 arm: the binding at the episode's current content_revision ----------------------------


def _read_v3(tx: Tx, episode_id: UUID, season_id: UUID, episode_number: int) -> EpisodeStoryView:
    fence = tx.fetchval(
        "SELECT content_revision FROM episode_tracks WHERE episode_id = %s", (episode_id,)
    )
    if fence is None:
        raise NotFound("no episode track for the v3 episode", episode_id=str(episode_id))
    binding = tx.fetchone(
        "SELECT season_id, episode_number, pack_record_id, pack_version, pack_sha256, "
        "story_lock_approval_event_id FROM v3_episode_story_bindings "
        "WHERE episode_id = %s AND content_revision = %s",
        (episode_id, fence),
    )
    if binding is None:
        raise NotFound(
            "no episode story binding at the episode's current content revision",
            episode_id=str(episode_id),
            content_revision=fence,
        )
    # B1R2-2: the binding's season is the EPISODE's season — a binding that is
    # internally consistent with another season (its approval, its pack, the
    # matching episode number) must not serve that season's story here
    if str(binding["season_id"]) != str(season_id):
        raise Conflict(
            "the binding belongs to a different season than the episode",
            episode_id=str(episode_id),
        )
    row = tx.fetchone(
        "SELECT payload, content_sha256 FROM v3_story_documents "
        "WHERE contract_type = 'episode' AND record_id = %s AND version = %s",
        (binding["pack_record_id"], binding["pack_version"]),
    )
    if row is None:
        raise NotFound(
            "the bound pack version does not exist",
            record_id=str(binding["pack_record_id"]),
            version=binding["pack_version"],
        )
    try:
        pack = EpisodePackV3.model_validate(row["payload"])
    except ValidationError as exc:
        raise Conflict("the bound pack fails its own schema") from exc
    verify_v3_record_hash(pack)
    if canonical_hash(pack) != row["content_sha256"]:
        raise Conflict(
            "the bound pack's stored document hash is invalid",
            episode_id=str(episode_id),
        )
    if pack.content_sha256 != binding["pack_sha256"]:
        # the binding pins the pack's seal (the RecordRef identity used by
        # StoryLockBindingV3's members and the PB-9 pins) — exact version, exact
        # seal, no tolerance
        raise Conflict(
            "the bound pack's seal does not match the binding",
            episode_id=str(episode_id),
        )

    # B1R2-2: the expected scope is DERIVED through the STORY LOCK approval —
    # §2.6 stores no planning_scope_id column; comparing the pack's scope with
    # the binding's season_id alone would reject extension packs. The referenced
    # event must BE one: a STORY LOCK APPROVE is the only approval authority for
    # the episode's story (a decided SEASON_CONCEPT approval or a STORY LOCK
    # rejection is not).
    approval = tx.fetchone(
        "SELECT gate_type, action, entity_type, entity_id, extension_id "
        "FROM approval_events WHERE id = %s",
        (binding["story_lock_approval_event_id"],),
    )
    if approval is None or approval["entity_type"] != "season":
        raise Conflict("the binding's STORY LOCK approval is not a season decision")
    if approval["gate_type"] != "STORY_LOCK" or approval["action"] != "APPROVE":
        raise Conflict(
            "the binding's approval is not a STORY LOCK approve",
            gate_type=approval["gate_type"],
            action=approval["action"],
        )
    if str(approval["entity_id"]) != str(binding["season_id"]):
        raise Conflict("the binding's approval belongs to a different season")
    if approval["extension_id"] is not None:
        extension = tx.fetchone(
            "SELECT season_id, episode_start, episode_end FROM season_extensions WHERE id = %s",
            (approval["extension_id"],),
        )
        if extension is None or str(extension["season_id"]) != str(binding["season_id"]):
            raise Conflict("the binding's approval names an extension of another season")
        expected_scope = approval["extension_id"]
        if not extension["episode_start"] <= binding["episode_number"] <= extension["episode_end"]:
            raise Conflict("the binding's episode number is outside the extension's range")
    else:
        expected_scope = binding["season_id"]

    if pack.planning_scope_id != expected_scope:
        raise Conflict(
            "the bound pack belongs to a different planning scope",
            pack_scope=str(pack.planning_scope_id),
            expected_scope=str(expected_scope),
        )
    if pack.episode_number != binding["episode_number"] or pack.episode_number != (episode_number):
        raise Conflict("the bound pack's episode number disagrees with the binding")
    return EpisodeStoryView(version="v3", pack_v3=pack)


# --- the v1 arm: a qualifying V2 pack when one exists, otherwise the V1 pair -----------------------


def _read_v1(tx: Tx, episode_id: UUID, episode: dict) -> EpisodeStoryView:
    candidates = tx.fetchall(
        "SELECT payload, payload_sha256 FROM v2_contract_documents "
        "WHERE contract_type = 'EpisodePack' AND current AND payload->>'episode_id' = %s",
        (str(episode_id),),
    )
    if len(candidates) > 1:
        raise Conflict(
            "more than one current V2 pack claims the episode",
            episode_id=str(episode_id),
        )
    if candidates:
        row = candidates[0]
        try:
            pack = EpisodePack.model_validate(row["payload"])
        except ValidationError as exc:
            raise Conflict("the selected V2 pack fails schema 2.0") from exc
        if canonical_hash(pack) != row["payload_sha256"]:
            raise Conflict(
                "the selected V2 pack's stored hash is invalid — no fallback",
                episode_id=str(episode_id),
            )
        return EpisodeStoryView(version="v2", pack=pack)

    plan_payload = episode["plan"]
    if plan_payload is None:
        raise NotFound(
            "no story for the v1 episode (neither a V2 pack nor a plan)",
            episode_id=str(episode_id),
        )
    try:
        plan = EpisodePlan.model_validate(plan_payload)
    except ValidationError as exc:
        raise Conflict("the v1 episode plan fails schema 1.0") from exc
    script: Script | None = None
    script_id = episode["current_script_id"]
    if script_id is not None:
        body = tx.fetchone("SELECT body, body_hash FROM scripts WHERE id = %s", (script_id,))
        if body is None:
            raise Conflict(
                "the episode's current script row does not exist",
                episode_id=str(episode_id),
            )
        try:
            script = Script.model_validate(body["body"])
        except ValidationError as exc:
            raise Conflict("the current script fails schema 1.0") from exc
        if canonical_hash(script) != body["body_hash"]:
            raise Conflict("the current script's stored hash is invalid")
    return EpisodeStoryView(version="v1", plan=plan, script=script)

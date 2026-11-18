"""``LlmStep``: a resumable LLM call as a job step (A0 spec §5.1, §5.7).

An LLM call is NOT a blocking call. The handler calls ``LlmStep.ensure(ctx, call)``
on every claim; the step is driven entirely by the durable operation's current
state and the gateway's answer, and every guarded write runs under the worker's
lease with freshly sampled time (A0R-1). Results:

- returns ``LlmDone`` when the call is finished (or a terminal replay of it);
- raises ``LlmWait`` / ``LlmDeferred`` / ``LlmBlocked`` / ``LlmLeaseLost`` (§5.2
  signals), plus ``LlmCancelled`` (→ ``Failed("CANCELLED")``) and
  ``LlmNeedsReconciliation`` (→ ``NeedsReconciliation``) for the two §5.1 rows
  whose results are ordinary handler outcomes rather than new signals;
- raises ``LlmCallFailed`` (a ``MicrodramaError``) for DONE + CAP_EXCEEDED /
  CLI_ERROR / PARSE_ERROR / DEADLINE / invalid output: an attempt failure the
  handler may catch to retry with a new ``logical_call_id``, or let fail.

The §5.1 table, row by row, lives in ``LlmStep.ensure``.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import replace as dataclass_replace
from datetime import datetime, timedelta
from typing import Any

from psycopg.types.json import Jsonb

from microdrama.config import Settings
from microdrama.contracts.cost import ProviderOperationResult, ProviderOperationState
from microdrama.contracts.enums import DeferReason, EffectKind, Provenance
from microdrama.contracts.errors import Conflict, MicrodramaError, SchemaInvalid
from microdrama.contracts.infra import Clock
from microdrama.core import provider_ops
from microdrama.core.jobs import (
    JobContext,
    JobService,
    LlmBlocked,
    LlmCancelled,
    LlmDeferred,
    LlmLeaseLost,
    LlmNeedsReconciliation,
    LlmWait,
)
from microdrama.llm.gateway_client import (
    GatewayApiError,
    GatewayTransportError,
    LlmGatewayClient,
)
from microdrama.llm.result_validation import validate_gateway_result
from microdrama.persistence import Database

GATEWAY_PROVIDER = "dramabox-llm-gateway"
GATEWAY_UNAVAILABLE_RETRY_MS = 60_000
MAX_TRANSPORT_FAILURES = 10
POLL_AFTER_MS = 5_000
DEADLINE_GRACE_S = 120
#: Deterministic invocation identity: the same logical call maps to the same
#: gateway invocation across claims, processes and transport recovery (A0C-5).
LLM_NS = uuid.UUID("6f4a1d54-3b6e-4a2f-9d18-a0d5b1f0c2e7")

#: §5.1: DONE outcomes that are attempt failures (the handler may retry with a
#: new logical call or fail); ISOLATION_* are handled separately (settle, block).
_ATTEMPT_FAILURE_OUTCOMES = frozenset({"CAP_EXCEEDED", "CLI_ERROR", "PARSE_ERROR", "DEADLINE"})

#: gateway admission refusal reasons → the closed DeferReason vocabulary (§5.2)
_REFUSAL_TO_DEFER: dict[str, DeferReason] = {
    "QUOTA_UNREADABLE": DeferReason.QUOTA_UNREADABLE,
    "QUOTA_5H": DeferReason.QUOTA_5H,
    "PACE_WEEK": DeferReason.PACE_WEEK,
    "CONCURRENCY": DeferReason.CONCURRENCY,
}


class LlmRouteDisabled(MicrodramaError):
    """The §5.7 composition gate refused the subscription route."""

    code = "LLM_ROUTE_DISABLED"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)


class GatewayUnhealthy(MicrodramaError):
    """The gateway health check failed or its policy identity is unexpected."""

    code = "LLM_GATEWAY_UNHEALTHY"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)


class LlmCallFailed(MicrodramaError):
    """The gateway finished the attempt with a failure outcome (§5.1)."""

    def __init__(self, outcome: str) -> None:
        super().__init__(f"the gateway attempt ended {outcome}")
        self.outcome = outcome


@dataclass(frozen=True)
class LlmDone:
    """The call's result, replayed identically on terminal re-claims."""

    invocation_id: str
    structured_output: dict[str, Any]
    structured_output_text: str
    model_usage: dict[str, Any]
    cost_estimate_microusd: int | None
    usage_unavailable: bool


@dataclass(frozen=True)
class FrozenLlmCall:
    """The immutable request, persisted as canonical text before any POST (§5.6).

    Transport recovery reuses the same ``logical_call_id``; a new content attempt
    gets a new one. Arbitrary JSON (the schema) is carried as canonical text so
    fractional bounds survive byte-exactly (A0R-10).

    AD5-1: ``policy_identity`` is part of the frozen request — the gateway
    freezes it at accept and binds every settled result to it, and admission
    refuses a request without one. ``LlmStep`` fills it from its expected
    (qualified) identity when a handler forgot, so the producer and the
    gateway's admission contract cannot diverge again.
    """

    logical_call_id: str
    profile: str
    model: str
    prompt_text: str
    schema_text: str
    max_budget_microusd: int
    deadline_s: int
    policy_identity: str | None = None
    season_id: uuid.UUID | None = None
    episode_id: uuid.UUID | None = None

    @property
    def invocation_id(self) -> str:
        return str(uuid.uuid5(LLM_NS, self.logical_call_id))

    @property
    def request_text(self) -> str:
        return json.dumps(
            {
                "model": self.model,
                "profile": self.profile,
                "prompt": self.prompt_text,
                "schema": json.loads(self.schema_text),
                "max_budget_microusd": self.max_budget_microusd,
                "deadline_s": self.deadline_s,
                "policy_identity": self.policy_identity,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    @property
    def request_sha256(self) -> str:
        return hashlib.sha256(self.request_text.encode("utf-8")).hexdigest()

    @property
    def frozen_call_text(self) -> str:
        return json.dumps(
            {
                "logical_call_id": self.logical_call_id,
                "profile": self.profile,
                "model": self.model,
                "prompt": self.prompt_text,
                "schema_text": self.schema_text,
                "max_budget_microusd": self.max_budget_microusd,
                "deadline_s": self.deadline_s,
                "policy_identity": self.policy_identity,
                "season_id": str(self.season_id) if self.season_id else None,
                "episode_id": str(self.episode_id) if self.episode_id else None,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    @property
    def frozen_call_sha256(self) -> str:
        return hashlib.sha256(self.frozen_call_text.encode("utf-8")).hexdigest()


def clamp_retry_ms(retry_at_ms: Any, now: datetime) -> int:
    """clamp(retry_at − now, 60 s, 6 h) as a duration (§5.1). Shared by the
    step and the auto-reconciler so refusal recovery keeps the gateway's quota
    deferral timing (A0-D fix1 AD-4)."""
    if not isinstance(retry_at_ms, int) or isinstance(retry_at_ms, bool):
        return GATEWAY_UNAVAILABLE_RETRY_MS
    delta = retry_at_ms - int(now.timestamp() * 1000)
    return max(60_000, min(delta, 6 * 3_600_000))


#: AD7-2: the complete result-payload evidence one attempt row pins. Absence
#: is evidence: the hash covers exactly the fields the payload carries, so a
#: replay that changes — or removes — any of them conflicts, and a payload the
#: record no longer exposes at all hashes differently from any payload.
#: AD8-1: the RAW quota/concurrency payloads join the vocabulary — the round-4
#: vocabulary stopped at their normalized derivatives' siblings, so adding
#: readings to a previously quota-less payload (a fabricated observation) or
#: changing ``quota_after``'s reset timing (normalized away by
#: ``reset(before) or reset(after)``) replayed without a Conflict.
_RESULT_EVIDENCE_FIELDS = (
    "outcome",
    "launched",
    "refusal_reason",
    "retry_at_ms",
    "policy_identity",
    "cli_version",
    "usage_unavailable",
    "started_at_ms",
    "ended_at_ms",
    "model_usage",
    "cost_estimate_microusd",
    "structured_output_text",
    "structured_output_sha256",
    "quota_before",
    "quota_after",
    "concurrent_jobs",
    "concurrent_jobs_ms",
)


def _attempt_result_evidence(record: dict[str, Any], attempt: int) -> dict[str, Any] | None:
    """The complete result evidence the record exposes for one attempt (AD7-2):
    the per-attempt payload from ``record["results"]`` — the durable result
    files the real gateway exposes for EVERY settled attempt in every status
    body — restricted to the evidence vocabulary. ``None`` when the record
    exposes no payload for the attempt; absence is evidence, so ``None`` hashes
    differently from any payload (an empty payload still differs: every field
    absent). AD8-1: the vocabulary includes the raw quota/concurrency payloads,
    so readings gained, changed or lost between settlements conflict — the
    quota_observations normalization never sees the raw evidence alone."""
    exposed = record.get("results")
    payload = exposed.get(str(attempt)) if isinstance(exposed, dict) else None
    if not isinstance(payload, dict):
        return None
    return {field: payload[field] for field in _RESULT_EVIDENCE_FIELDS if field in payload}


def _attempt_evidence_sha(entry: dict[str, Any], result_evidence: dict[str, Any] | None) -> str:
    """The evidence hash for one gateway attempt (AD-10/AD7-2): the attempt
    entry as the gateway reported it TOGETHER WITH the complete result payload
    the record exposes for that attempt. Deliberately independent of which
    settlement mirrors it — the entry plus its result payload IS the per-attempt
    evidence, so a later settlement of another attempt replays identically,
    while any changed field (outcome, launched, refusal, timing — or, per
    AD7-2, the payload's identity, CLI version, usage availability, timing,
    usage, cost or output, or the removal of any of them; or, per AD8-1, the
    raw quota/concurrency payloads, including their presence) is a conflict."""
    return hashlib.sha256(
        json.dumps(
            {"attempt": entry, "result": result_evidence},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()


def _quota_observation_values(result: dict[str, Any]) -> tuple | None:
    """Map §3.5 quota readings to a quota_observations row; None when the
    result carries no readings at all (nothing to observe).

    AD5-5: A0-R1's ``strict_quota_snapshot`` emits ``5h_bp``/``5h_reset_ms``/
    ``week_bp``/``week_reset_ms`` — read exactly those names (the gateway-side
    spellings round 1 read lost both five-hour readings and both resets)."""
    before = result.get("quota_before")
    after = result.get("quota_after")
    if not isinstance(before, dict) and not isinstance(after, dict):
        return None

    def bp(reading: Any, key: str) -> int | None:
        value = reading.get(key) if isinstance(reading, dict) else None
        return int(value) if isinstance(value, int) and not isinstance(value, bool) else None

    def reset(reading: Any, key: str) -> int | None:
        value = reading.get(key) if isinstance(reading, dict) else None
        return int(value) if isinstance(value, int) and not isinstance(value, bool) else None

    five_before, five_after = bp(before, "5h_bp"), bp(after, "5h_bp")
    week_before, week_after = bp(before, "week_bp"), bp(after, "week_bp")
    unreadable = bool(
        (isinstance(before, dict) and before.get("unreadable"))
        or (isinstance(after, dict) and after.get("unreadable"))
    )
    complete = None not in (five_before, five_after, week_before, week_after)
    uncertainty: list[str] = []
    if unreadable:
        uncertainty.append("quota_unreadable")
    if not complete:
        uncertainty.append("incomplete_readings")
    concurrent = result.get("concurrent_jobs", result.get("concurrent_jobs_ms"))
    return (
        five_before,
        five_after,
        reset(before, "5h_reset_ms") or reset(after, "5h_reset_ms"),
        week_before,
        week_after,
        reset(before, "week_reset_ms") or reset(after, "week_reset_ms"),
        unreadable,
        int(concurrent) if isinstance(concurrent, int) and not isinstance(concurrent, bool) else 0,
        Jsonb(uncertainty),
    )


#: quota_observations columns in insert order (AD5-6 compare-before-mutate)
_QUOTA_COLUMNS = (
    "five_hour_before_bp",
    "five_hour_after_bp",
    "five_hour_reset_at_ms",
    "week_before_bp",
    "week_after_bp",
    "week_reset_at_ms",
    "unreadable",
    "concurrent_jobs_ms",
)


def _record_quota_observation(tx, invocation_id: str, attempt: int, result: dict[str, Any]) -> None:
    """One quota observation for one (invocation, attempt), compare-before-
    mutate (AD5-6): an identical replay is a no-op, a conflicting replay is a
    Conflict — never a silent DO NOTHING that keeps stale evidence. AD6-5:
    field absence is evidence too — a replay whose readings vanished while a
    row exists for the attempt is a Conflict (round 2 returned early and
    silently kept the recorded row)."""
    quota_values = _quota_observation_values(result)
    if quota_values is None:
        existing = tx.fetchone(
            "SELECT 1 FROM quota_observations WHERE invocation_id = %s AND attempt = %s",
            (uuid.UUID(invocation_id), attempt),
        )
        if existing is not None:
            raise Conflict(
                "recorded quota evidence removed by a result without readings",
                summary=f"{invocation_id}#{attempt}",
            )
        return
    *readings, uncertainty = quota_values
    existing = tx.fetchone(
        "SELECT * FROM quota_observations WHERE invocation_id = %s AND attempt = %s",
        (uuid.UUID(invocation_id), attempt),
    )
    if existing is not None:
        for column, new_value in zip(_QUOTA_COLUMNS, readings, strict=True):
            if existing[column] != new_value:
                raise Conflict(
                    "conflicting quota evidence replayed for the same attempt",
                    summary=f"{invocation_id}#{attempt}",
                )
        if list(existing["uncertainty"] or []) != list(uncertainty.obj):
            raise Conflict(
                "conflicting quota evidence replayed for the same attempt",
                summary=f"{invocation_id}#{attempt}",
            )
        return  # identical evidence: a no-op
    tx.execute(
        "INSERT INTO quota_observations (invocation_id, attempt, five_hour_before_bp, "
        "five_hour_after_bp, five_hour_reset_at_ms, week_before_bp, week_after_bp, "
        "week_reset_at_ms, unreadable, concurrent_jobs_ms, uncertainty) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (uuid.UUID(invocation_id), attempt, *quota_values),
    )


def mirror_invocation_result(
    tx,
    invocation_id: str,
    record: dict[str, Any],
    result: dict[str, Any],
    structured_output_text: str | None,
) -> None:
    """Mirror a settled gateway result onto the invocation records (§5.6),
    inside the caller's transaction. Shared by ``LlmStep``, the auto-reconciler
    and the cancellation adoption.

    A0-D fix1 AD-10: EVERY settled attempt in the gateway record is persisted
    (append-only, identical replay a no-op, a conflicting replay for the same
    (invocation, attempt) a Conflict — never a silent ignore), and the settled
    attempt's quota observation is inserted when the result carries readings.

    A0-D fix2 AD5-6: the invocation-level result evidence is compared before
    mutation too — a replay of the SAME attempt with a changed output/hash,
    usage, cost or quota raises Conflict, while a genuinely later attempt
    supersedes the mirror. AD5-7: every historical attempt result the record
    exposes (``record["results"]``) is harvested, so quota observations a
    missed poll never saw are recovered by any later settlement.
    AD7-2: the per-attempt row pins the COMPLETE result evidence — the entry
    plus the payload the record exposes for that attempt (identity, CLI
    version, usage availability, timing, usage, cost, output) — so a
    historical replay below prior_max with a changed or removed payload field
    is a Conflict too, never a silent pass through the quota-only path.
    AD8-1: the pinned payload includes the RAW quota/concurrency evidence
    (``quota_before``/``quota_after``/``concurrent_jobs``/``concurrent_jobs_ms``,
    presence included), so readings a settlement never saw — or reset timing
    normalized away by the quota-row reader — conflict before any quota
    observation is written."""
    attempts = record.get("attempts") or []
    latest = attempts[-1] if attempts else {}
    number = int(latest.get("attempt") or 1)
    # AD6-6: bind the exposed result to ITS attempt. A result naming an
    # earlier attempt (the status body still carrying attempt 1's result after
    # a readmission and a queued cancellation 2) is never THIS settlement's
    # evidence: the invocation settles from the latest attempt's own entry,
    # and the stale result's readings are attributed to their own attempt
    # below. A result with no attempt claim is the settlement's own (round-2
    # compatibility for partial payloads).
    claimed_attempt = result.get("attempt")
    result_attempt = (
        claimed_attempt
        if isinstance(claimed_attempt, int)
        and not isinstance(claimed_attempt, bool)
        and claimed_attempt >= 1
        else None
    )
    stale_result = result_attempt is not None and result_attempt != number
    prior = tx.fetchone(
        "SELECT max(attempt) AS prior_max FROM llm_invocation_attempts WHERE invocation_id = %s",
        (uuid.UUID(invocation_id),),
    )
    prior_max = prior["prior_max"] if prior is not None else None
    existing_invocation = tx.fetchone(
        "SELECT outcome, structured_output_sha256, model_usage, cost_estimate_microusd, "
        "policy_identity, cli_version, usage_unavailable, started_at_ms, ended_at_ms "
        "FROM llm_invocations WHERE invocation_id = %s",
        (uuid.UUID(invocation_id),),
    )
    settled = result
    settled_text = structured_output_text
    if stale_result:
        # a result-less settlement (a queued cancellation): the evidence is
        # the attempt's own ENTRY; the identity columns belong to the frozen
        # call and are preserved — never taken from, or erased by, a result
        # this attempt never wrote
        settled = dict(latest)
        if existing_invocation is not None:
            settled.setdefault("policy_identity", existing_invocation["policy_identity"])
            settled.setdefault("cli_version", existing_invocation["cli_version"])
            settled.setdefault("usage_unavailable", existing_invocation["usage_unavailable"])
            settled.setdefault("started_at_ms", existing_invocation["started_at_ms"])
        settled_text = None
    new_outcome = settled.get("outcome") or latest.get("outcome")
    new_usage = settled.get("model_usage") or {}
    new_cost = settled.get("cost_estimate_microusd")
    new_sha = (
        hashlib.sha256(settled_text.encode("utf-8")).hexdigest()
        if isinstance(settled_text, str)
        else None
    )
    # AD6-5: the comparison covers the COMPLETE per-attempt evidence — not
    # just outcome/output/usage/cost (round 2) but the identity, CLI version,
    # usage availability and timing columns too: auxiliary evidence is as
    # binding as the output, on the settlement side as on the replay side
    mirror_update = (
        existing_invocation is None
        or prior_max is None
        or number != prior_max
        or (
            existing_invocation["outcome"] == new_outcome
            and existing_invocation["structured_output_sha256"] == new_sha
            and (existing_invocation["model_usage"] or {}) == new_usage
            and existing_invocation["cost_estimate_microusd"] == new_cost
            and existing_invocation["policy_identity"] == settled.get("policy_identity")
            and existing_invocation["cli_version"] == settled.get("cli_version")
            and bool(existing_invocation["usage_unavailable"])
            == bool(settled.get("usage_unavailable"))
            and existing_invocation["started_at_ms"] == settled.get("started_at_ms")
            and existing_invocation["ended_at_ms"] == settled.get("ended_at_ms")
        )
    )
    if not mirror_update:
        # AD5-6/AD6-5: the SAME attempt replayed with different result
        # evidence — a Conflict, never an overwrite (round 1 replaced the
        # output while the old quota row stayed; round 2 missed the auxiliary
        # fields)
        raise Conflict(
            "conflicting gateway result replayed for the same attempt",
            summary=f"{invocation_id}#{number}",
        )
    if existing_invocation is None or prior_max is None or number > prior_max:
        tx.execute(
            "UPDATE llm_invocations SET outcome = %s, model_usage = %s, "
            "cost_estimate_microusd = %s, usage_unavailable = %s, "
            "policy_identity = %s, cli_version = %s, started_at_ms = %s, ended_at_ms = %s, "
            "structured_output_text = %s, structured_output_sha256 = %s "
            "WHERE invocation_id = %s",
            (
                new_outcome,
                Jsonb(new_usage),
                new_cost,
                bool(settled.get("usage_unavailable")),
                settled.get("policy_identity"),
                settled.get("cli_version"),
                settled.get("started_at_ms"),
                settled.get("ended_at_ms"),
                settled_text,
                new_sha,
                uuid.UUID(invocation_id),
            ),
        )
    # number < prior_max: a stale earlier record — keep the newer evidence
    for entry in attempts:
        entry_number = entry.get("attempt")
        if not isinstance(entry_number, int) or entry_number < 1:
            continue
        is_latest = entry_number == number
        # only settled attempts are evidence (§5.6): the entry carries the
        # settlement for earlier attempts; the latest attempt is evidenced by
        # THIS settlement's result when the entry predates it
        effective = dict(entry)
        if is_latest:
            # fill ONLY from fields a later record of the same attempt carries
            # identically, so the evidence hash never depends on which
            # settlement first persisted the row
            effective.setdefault("outcome", settled.get("outcome"))
            if "launched" not in effective and settled.get("launched") is not None:
                effective["launched"] = settled["launched"]
        if not effective.get("outcome"):
            continue  # an unsettled attempt has nothing to record yet
        # AD7-2: the row pins the COMPLETE per-attempt evidence — the entry
        # AND the result payload the record exposes for this attempt — so a
        # historical replay with a changed (or vanished) payload field is a
        # Conflict even when its attempt number is below prior_max and the
        # invocation-level comparison never runs
        evidence = _attempt_evidence_sha(effective, _attempt_result_evidence(record, entry_number))
        existing = tx.fetchone(
            "SELECT result_sha256 FROM llm_invocation_attempts "
            "WHERE invocation_id = %s AND attempt = %s",
            (uuid.UUID(invocation_id), entry_number),
        )
        if existing is not None:
            if existing["result_sha256"] != evidence:
                raise Conflict(
                    "conflicting gateway evidence replayed for the same attempt",
                    summary=f"{invocation_id}#{entry_number}",
                )
            continue  # identical evidence: a no-op
        tx.execute(
            "INSERT INTO llm_invocation_attempts (invocation_id, attempt, outcome, "
            "launched, refusal_reason, retry_at_ms, result_sha256, ended_at_ms) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                uuid.UUID(invocation_id),
                entry_number,
                effective["outcome"],
                bool(effective.get("launched", False)),
                effective.get("refusal_reason"),
                effective.get("retry_at_ms"),
                evidence,
                effective.get("ended_at_ms"),
            ),
        )
    # AD5-7: the settlement's own result, then every historical attempt result
    # the record exposes — missed observations are recoverable at any later
    # settlement (each through the AD5-6 compare-before-mutate path).
    # AD6-6: a result naming an earlier attempt contributes its readings to
    # THAT attempt, never to the latest one
    _record_quota_observation(tx, invocation_id, result_attempt or number, result)
    exposed = record.get("results")
    if isinstance(exposed, dict):
        for key, payload in exposed.items():
            try:
                exposed_attempt = int(key)
            except (TypeError, ValueError):
                continue
            if exposed_attempt == number or not isinstance(payload, dict):
                continue
            _record_quota_observation(tx, invocation_id, exposed_attempt, payload)


def frozen_schema_text(db, invocation_id: str) -> str | None:
    """The frozen call's schema text for an invocation (§5.6: persisted as
    canonical text inside ``frozen_call_text``). Shared by the reconciler and
    the cancellation adoption (AD5-4)."""
    try:
        with db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT frozen_call_text FROM llm_invocations WHERE invocation_id = %s",
                (uuid.UUID(invocation_id),),
            )
    except ValueError:
        return None
    if row is None:
        return None
    try:
        return json.loads(row["frozen_call_text"]).get("schema_text") or None
    except (ValueError, TypeError):
        return None


def frozen_policy_identity(db, invocation_id: str) -> str | None:
    """The policy identity frozen into the persisted call (AD6-1/AD6-4): the
    authority for an EXISTING invocation, keyed by invocation id like
    ``frozen_schema_text``. The identity is populated ONCE at the first freeze
    and reloaded from ``frozen_call_text`` on every later claim — never
    refilled from current configuration, so a configuration change (A→B) can
    never move the request hash of an invocation already frozen under A, and
    recovery (the reconciler, the cancellation adoption) always binds DONE
    validation to the invocation's OWN identity, not the caller's current
    configuration."""
    try:
        key = uuid.UUID(invocation_id)
        column = "invocation_id"
    except ValueError:
        key = invocation_id
        column = "logical_call_id"
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            f"SELECT frozen_call_text FROM llm_invocations WHERE {column} = %s",
            (key,),
        )
    if row is None:
        return None
    try:
        identity = json.loads(row["frozen_call_text"]).get("policy_identity")
    except (ValueError, TypeError):
        return None
    return identity if isinstance(identity, str) and identity else None


def require_llm_route(
    settings: Settings,
    client: LlmGatewayClient,
    *,
    expected_policy_identity: str | None,
) -> None:
    """The §5.7 composition gate, checked at startup and at every dispatch:
    the paid-external effect authorised, the subscription route selected, and the
    gateway healthy with the expected policy identity."""
    settings.require_effect(EffectKind.PAID_REQUEST, what="the llm subscription route")
    if settings.llm_route != "subscription":
        raise LlmRouteDisabled(
            f"MICRODRAMA_LLM_ROUTE is {settings.llm_route!r}, not 'subscription'"
        )
    try:
        health = client.health()
    except GatewayTransportError as exc:
        raise GatewayUnhealthy(f"gateway health unreachable: {exc}") from exc
    except GatewayApiError as exc:
        raise GatewayUnhealthy(f"gateway health failed: {exc.status} {exc.code}") from exc
    if not health.get("ok"):
        raise GatewayUnhealthy(f"gateway health is not ok: {health}")
    identity = (health.get("policy_identity") or {}).get("expected")
    if expected_policy_identity is not None and identity != expected_policy_identity:
        raise GatewayUnhealthy(
            f"gateway policy identity {identity!r} != expected {expected_policy_identity!r}"
        )


class _RecoveryClock:
    """Wraps the step's clock, pinning an explicit ``now`` when the recovery
    caller supplies one (tests do; the pass passes none)."""

    def __init__(self, clock: Clock, pinned: datetime | None) -> None:
        self._clock = clock
        self._pinned = pinned

    def now(self) -> datetime:
        return self._pinned if self._pinned is not None else self._clock.now()


class LlmStep:
    """The §5.1 state-driven step. One instance per composition; thread-safe by
    lease discipline (one job, one worker at a time)."""

    def __init__(
        self,
        jobs: JobService,
        db: Database,
        client: LlmGatewayClient,
        clock: Clock,
        settings: Settings,
        *,
        expected_policy_identity: str | None = None,
        provenance: Provenance = Provenance.LIVE_PROVIDER,
        gateway_unavailable_retry_ms: int = GATEWAY_UNAVAILABLE_RETRY_MS,
        max_transport_failures: int = MAX_TRANSPORT_FAILURES,
        gate: bool = True,
        admission: Callable[[Any, JobContext], None] | None = None,
    ) -> None:
        self._jobs = jobs
        self._db = db
        self._client = client
        self._clock = clock
        self._settings = settings
        self._expected_policy_identity = expected_policy_identity
        self._provenance = provenance
        self._gateway_unavailable_retry_ms = gateway_unavailable_retry_ms
        self._max_transport_failures = max_transport_failures
        self._gate = gate
        # A3 §3.2 (the admission seam): an injected callable invoked at the TOP of
        # _begin_under_lease's and _rearm_under_lease's own transactions, before
        # _guarded — the V3 composition passes the fence (fence SHARE #2/3 incl.
        # ancestor → lease_guard job SHARE → begin/rearm). Stale →
        # StaleContentRevision before any provider call; cancelled scope →
        # ScopeCancelled; V1 compositions pass None and keep A0R-1 unchanged.
        self._admission = admission

    # -- public entry ----------------------------------------------------------------------

    def settle_under_recovery(
        self,
        job_id: uuid.UUID,
        operation_id: uuid.UUID,
        invocation_id: str,
        *,
        record: dict[str, Any] | None,
        now: datetime | None = None,
    ) -> str:
        """A3 §3.2/§4.1 (N3R2-2): the observation/settlement entry — the same
        state dispatch as ``ensure`` over the gateway's answer (fetched OUTSIDE
        by the caller), but NEVER under ``_guarded`` (that guard requires a
        RUNNING job with a live lease, which a CANCELLED or stale
        NEEDS_RECONCILIATION job cannot satisfy) and structurally never calls
        ``_begin_under_lease``/``_rearm_under_lease``/``_submit``: a NOT_FOUND
        operation in recovery is recorded and left, never rearmed (N3R2-1).
        Ordered ``fence_classify`` scope locking replaces admission rejection —
        the settlement commits evidence and accounting; only current execution
        may install content, and this path is never current execution."""
        from microdrama.llm.cancel_outbox import settle_llm_under_recovery

        return settle_llm_under_recovery(
            self._db,
            job_id=job_id,
            operation_id=operation_id,
            invocation_id=invocation_id,
            record=record,
            clock=_RecoveryClock(self._clock, now),
            provenance=self._provenance,
            expected_policy_identity=self._expected_policy_identity,
        )

    def ensure(self, ctx: JobContext, call: FrozenLlmCall) -> LlmDone:
        """Drive the step from the operation's current state (the §5.1 table).

        The §5.7 composition gate is an ADMISSION check: it runs wherever new
        external work would be created (before begin/rearm and in the
        PENDING_SUBMIT submit path), while existing operations stay pollable
        and settleable through explicit recovery handling when the gateway is
        red or unreachable (AD-6/AD5-9)."""
        invocation_id = call.invocation_id
        call, identity_binding = self._with_frozen_identity(call)
        existing_state = self._existing_operation_state(call)
        if existing_state is None or existing_state in (
            ProviderOperationState.NOT_FOUND,
            ProviderOperationState.REFUSED_PRELAUNCH,
        ):
            # AD5-9: gate new admissions BEFORE creating/rearming their
            # intent — a red-but-reachable gateway must refuse here, not one
            # PENDING_SUBMIT operation later. Settlement of existing work
            # never passes this way (the states below skip the gate).
            self._gate_for_admission(call, identity_binding=identity_binding)
        op = self._begin_under_lease(ctx, call)
        state = op.state
        if state is ProviderOperationState.NOT_FOUND:
            op = self._rearm_under_lease(ctx, op, call)
            state = op.state
        elif state is ProviderOperationState.REFUSED_PRELAUNCH:
            op = self._rearm_under_lease(ctx, op, call)
            state = op.state
        if state is ProviderOperationState.PENDING_SUBMIT:
            return self._submit(ctx, call, op, identity_binding=identity_binding)
        if state in (ProviderOperationState.SUBMITTED, ProviderOperationState.RUNNING):
            return self._poll(ctx, call, op)
        if state is ProviderOperationState.SUCCEEDED:
            return self._terminal_replay(call)
        if state is ProviderOperationState.FAILED:
            raise LlmCallFailed(self._failed_code(op))
        if state is ProviderOperationState.CANCELLED:
            raise LlmCancelled(invocation_id)
        if state is ProviderOperationState.UNKNOWN:
            raise LlmNeedsReconciliation(
                invocation_id, "the operation is UNKNOWN; reconcile before any resubmission"
            )
        raise SchemaInvalid(f"unexpected provider operation state {state}")  # pragma: no cover

    # -- guarded writes (A0R-1: lease + fresh time in the same transaction) ------------------

    def _with_frozen_identity(self, call: FrozenLlmCall) -> tuple[FrozenLlmCall, str | None]:
        """AD5-1/AD6-1: the frozen request ALWAYS carries a policy identity —
        populated ONCE at the first freeze and, for an EXISTING invocation,
        RELOADED from the persisted frozen call on every later claim (never
        refilled from current configuration, so an A→B configuration change
        can never move the request hash of an invocation frozen under A).
        Returns the call and its binding identity: the persisted identity for
        an existing invocation (the frozen contract), None for a first freeze
        (the configured identity fills it; ``_gate_for_admission`` binds the
        admission to whichever it receives). NEITHER known is a configuration
        error surfaced immediately; a frozen identity other than the bound one
        is an admission refusal."""
        if call.policy_identity is None:
            persisted = frozen_policy_identity(self._db, call.invocation_id)
            if persisted is not None:
                return dataclass_replace(call, policy_identity=persisted), persisted
            if self._expected_policy_identity is None:
                raise SchemaInvalid(
                    "the frozen LLM call has no policy identity and the step has no "
                    "expected identity configured; the gateway refuses identity-less "
                    "requests at accept (AD5-1)"
                )
            return (
                dataclass_replace(call, policy_identity=self._expected_policy_identity),
                None,
            )
        persisted = frozen_policy_identity(self._db, call.invocation_id)
        return call, persisted

    def _existing_operation_state(self, call: FrozenLlmCall) -> ProviderOperationState | None:
        """The operation's state for this frozen call, if one exists (read-only;
        ``begin`` remains the idempotent writer under the lease)."""
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT state FROM provider_operations WHERE provider = %s AND client_token = %s",
                (GATEWAY_PROVIDER, call.invocation_id),
            )
        return ProviderOperationState(row["state"]) if row is not None else None

    def _guarded(self, ctx: JobContext, tx):
        """Prove the lease inside ``tx``; a lost lease becomes ``LlmLeaseLost``."""
        try:
            self._jobs.lease_guard(tx, ctx.job.id, worker_id=ctx.worker_id, now=self._clock.now())
        except Conflict as exc:
            raise LlmLeaseLost() from exc

    def _begin_under_lease(self, ctx: JobContext, call: FrozenLlmCall):
        now = self._clock.now()
        with self._db.transaction() as tx:
            if self._admission is not None:
                self._admission(tx, ctx)
            self._guarded(ctx, tx)
            op = provider_ops.begin(
                tx,
                provider=GATEWAY_PROVIDER,
                operation_kind=provider_ops.LLM_SUBSCRIPTION_KIND,
                client_token=call.invocation_id,
                request_hash=call.request_sha256,
                job_id=ctx.job.id,
                deadline_at=now + timedelta(seconds=call.deadline_s + DEADLINE_GRACE_S),
                reservation_id=None,
                episode_id=call.episode_id,
                now=now,
            )
            self._ensure_invocation_row(tx, call, op.operation_id, ctx)
            return op

    def _rearm_under_lease(self, ctx: JobContext, op, call: FrozenLlmCall):
        now = self._clock.now()
        with self._db.transaction() as tx:
            if self._admission is not None:
                self._admission(tx, ctx)
            self._guarded(ctx, tx)
            return provider_ops.resubmit_allowed(
                tx,
                op.operation_id,
                now=now,
                deadline_at=now + timedelta(seconds=call.deadline_s + DEADLINE_GRACE_S),
            )

    def _record_under_lease(
        self,
        ctx: JobContext,
        op,
        result: ProviderOperationResult,
        *,
        invocation: tuple[str, dict[str, Any], dict[str, Any], str | None] | None = None,
    ):
        """Record the operation result (and optionally the invocation metering
        mirror) under the lease, in one transaction with fresh time."""
        with self._db.transaction() as tx:
            self._guarded(ctx, tx)
            updated = provider_ops.record_result(tx, op.operation_id, result, now=self._clock.now())
            if invocation is not None:
                invocation_id, record, result_payload, structured_text = invocation
                mirror_invocation_result(tx, invocation_id, record, result_payload, structured_text)
            return updated

    # -- records (§5.6) ----------------------------------------------------------------------

    def _ensure_invocation_row(
        self, tx, call: FrozenLlmCall, operation_id: uuid.UUID, ctx: JobContext
    ) -> None:
        """Insert the llm_invocations row once; identical replays are no-ops."""
        existing = tx.fetchone(
            "SELECT frozen_call_sha256 FROM llm_invocations WHERE logical_call_id = %s",
            (call.logical_call_id,),
        )
        if existing is not None:
            if existing["frozen_call_sha256"] != call.frozen_call_sha256:
                raise Conflict(
                    "the same logical call was frozen with different content",
                    summary=call.logical_call_id,
                )
            return
        tx.execute(
            "INSERT INTO llm_invocations (id, logical_call_id, invocation_id, operation_id, "
            "job_id, season_id, episode_id, profile, model, max_budget_microusd, "
            "frozen_call_text, frozen_call_sha256) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                uuid.uuid4(),
                call.logical_call_id,
                call.invocation_id,
                operation_id,
                ctx.job.id,
                call.season_id,
                call.episode_id,
                call.profile,
                call.model,
                call.max_budget_microusd,
                call.frozen_call_text,
                call.frozen_call_sha256,
            ),
        )

    def _latest_attempt(self, record: dict[str, Any]) -> dict[str, Any] | None:
        attempts = record.get("attempts") or []
        return attempts[-1] if attempts else None

    # -- §5.1: PENDING_SUBMIT ---------------------------------------------------------------

    def _gate_for_admission(
        self, call: FrozenLlmCall | None = None, *, identity_binding: str | None = None
    ) -> None:
        """The §5.7 gate at every dispatch that would CREATE external work
        (AD-6): the paid effect, the subscription route, and gateway health
        with the expected policy identity. A health probe that cannot be
        answered (transport) is NOT admission evidence — the POST's own
        transport split decides, so the documented connect-level deferral path
        still runs during an outage.

        AD5-1: with a ``call``, the frozen identity is bound to qualification
        — a call frozen with an identity other than the bound one never POSTs.
        AD6-1: the binding is the PERSISTED frozen identity for an existing
        invocation (work already committed to identity A still replays when
        the configuration has moved to B, against the gateway still qualified
        as A); the configured identity binds a first freeze."""
        if not self._gate:
            return
        self._settings.require_effect(EffectKind.PAID_REQUEST, what="the llm subscription route")
        if self._settings.llm_route != "subscription":
            raise LlmRouteDisabled(
                f"MICRODRAMA_LLM_ROUTE is {self._settings.llm_route!r}, not 'subscription'"
            )
        binding = identity_binding or self._expected_policy_identity
        if call is not None and binding is not None and call.policy_identity != binding:
            raise GatewayUnhealthy(
                f"the frozen call's policy identity {call.policy_identity!r} != the "
                f"qualified identity {binding!r}"
            )
        try:
            health = self._client.health()
        except (GatewayTransportError, GatewayApiError):
            return  # the POST decides: connect-level → NOT_FOUND + deferral
        if not health.get("ok"):
            raise GatewayUnhealthy(f"gateway health is not ok: {health}")
        identity = (health.get("policy_identity") or {}).get("expected")
        if binding is not None and identity != binding:
            raise GatewayUnhealthy(f"gateway policy identity {identity!r} != expected {binding!r}")

    def _submit(
        self,
        ctx: JobContext,
        call: FrozenLlmCall,
        op,
        *,
        identity_binding: str | None = None,
    ) -> LlmDone:
        invocation_id = call.invocation_id
        self._gate_for_admission(call, identity_binding=identity_binding)
        try:
            accepted = self._client.accept(invocation_id, call.request_text)
        except GatewayTransportError as exc:
            if exc.not_sent:  # connect-level: provably not sent
                return self._transport_not_sent(ctx, call, op)
            return self._transport_ambiguous(ctx, call, op)
        # a fresh accept (or an idempotent replay of the same hash)
        state = accepted.get("state")
        invocation_mirror = None
        if state == "REFUSED":
            # a prior admission refusal is settled; readmit to a new attempt.
            # AD5-7: the refusal settlement is mirrored BEFORE the readmit —
            # from the accept response's own record (its latest attempt IS the
            # refused one), so the attempt row and its quota observation are
            # preserved instead of lost to the readmission
            latest = self._latest_attempt(accepted)
            prior = int(latest["attempt"]) if latest else 1
            invocation_mirror = (
                invocation_id,
                accepted,
                accepted.get("result") or {},
                None,
            )
            readmitted = self._client.readmit(invocation_id, prior)
            state = readmitted.get("state") or state
        self._record_under_lease(
            ctx,
            op,
            self._result(op, ProviderOperationState.SUBMITTED, external_id=invocation_id),
            invocation=invocation_mirror,
        )
        self._reset_transport_failures(call)
        raise LlmWait(invocation_id, POLL_AFTER_MS)

    def _transport_not_sent(self, ctx: JobContext, call: FrozenLlmCall, op) -> LlmDone:
        """Connect-level failure: NOT_FOUND with transport evidence + a bounded
        deferral; MAX_TRANSPORT_FAILURES consecutive failures block the step."""
        failures = self._bump_transport_failures(call)
        self._record_under_lease(
            ctx,
            op,
            self._result(op, ProviderOperationState.NOT_FOUND, error_code="TRANSPORT_NOT_SENT"),
        )
        if failures >= self._max_transport_failures:
            raise LlmBlocked(
                f"{failures} consecutive gateway-unavailable failures for {call.logical_call_id}"
            )
        raise LlmDeferred(DeferReason.GATEWAY_UNAVAILABLE, self._gateway_unavailable_retry_ms)

    def _transport_ambiguous(self, ctx: JobContext, call: FrozenLlmCall, op) -> LlmDone:
        """A failure after the request may have been sent: one bounded GET decides
        (§5.1); still unreachable leaves the operation PENDING_SUBMIT for the
        auto-reconciler."""
        try:
            record = self._client.get_status(call.invocation_id)
        except GatewayTransportError as exc:
            raise LlmNeedsReconciliation(
                call.invocation_id,
                f"transport ambiguous and the gateway is unreachable: {exc}",
            ) from exc
        if record is None:  # 404: the gateway never accepted it
            self._record_under_lease(
                ctx,
                op,
                self._result(op, ProviderOperationState.NOT_FOUND, error_code="TRANSPORT_NOT_SENT"),
            )
            raise LlmDeferred(DeferReason.GATEWAY_UNAVAILABLE, self._gateway_unavailable_retry_ms)
        self._record_under_lease(
            ctx,
            op,
            self._result(op, ProviderOperationState.SUBMITTED, external_id=call.invocation_id),
        )
        self._reset_transport_failures(call)
        raise LlmWait(call.invocation_id, POLL_AFTER_MS)

    # -- §5.1: SUBMITTED / RUNNING ----------------------------------------------------------

    def _poll(self, ctx: JobContext, call: FrozenLlmCall, op) -> LlmDone:
        invocation_id = call.invocation_id
        try:
            record = self._client.get_status(invocation_id)
        except GatewayTransportError as exc:
            # polling is itself reconciliation (claim() does not quarantine
            # WAITING_EXTERNAL): leave everything untouched and wait again
            raise LlmWait(invocation_id, POLL_AFTER_MS) from exc
        if record is None:
            # previously accepted work has vanished: NOT_FOUND or readmission needs
            # authoritative no-execution evidence → UNKNOWN (A0S-2)
            self._record_under_lease(ctx, op, self._result(op, ProviderOperationState.UNKNOWN))
            raise LlmNeedsReconciliation(
                invocation_id,
                "the gateway no longer knows an invocation it previously accepted",
            )
        state = record.get("state")
        result = record.get("result") or {}
        if state in ("ACCEPTED", "LAUNCH_INTENT", "RUNNING", "CANCEL_REQUESTED"):
            if op.state is ProviderOperationState.SUBMITTED:
                self._record_under_lease(
                    ctx,
                    op,
                    self._result(op, ProviderOperationState.RUNNING, external_id=invocation_id),
                )
            raise LlmWait(invocation_id, POLL_AFTER_MS)
        if state == "DONE":
            return self._done(ctx, call, op, record, result)
        if state == "REFUSED":
            reason = str(result.get("refusal_reason") or "QUOTA_UNREADABLE")
            retry_at_ms = result.get("retry_at_ms")
            self._record_under_lease(
                ctx,
                op,
                self._result(
                    op,
                    ProviderOperationState.REFUSED_PRELAUNCH,
                    launched=False,
                    refusal_reason=reason,
                    retry_after_ms=self._clamp_retry(retry_at_ms),
                ),
                invocation=(invocation_id, record, result, None),  # AD-10: the attempt is evidence
            )
            raise LlmDeferred(
                _REFUSAL_TO_DEFER.get(reason, DeferReason.QUOTA_UNREADABLE),
                self._clamp_retry(retry_at_ms),
            )
        if state == "CANCELLED":
            self._record_under_lease(
                ctx,
                op,
                self._result(op, ProviderOperationState.CANCELLED),
                invocation=(invocation_id, record, result, None),  # AD-10: keep the attempt
            )
            raise LlmCancelled(invocation_id)
        if state == "UNKNOWN":
            self._record_under_lease(ctx, op, self._result(op, ProviderOperationState.UNKNOWN))
            raise LlmNeedsReconciliation(invocation_id, "the gateway reports UNKNOWN")
        raise SchemaInvalid(f"unexpected gateway state {state!r}")  # pragma: no cover

    def _done(
        self, ctx: JobContext, call: FrozenLlmCall, op, record: dict, result: dict
    ) -> LlmDone:
        outcome = str(result.get("outcome") or "")
        invocation_id = call.invocation_id
        mirror = (invocation_id, record, result, result.get("structured_output_text"))
        if outcome == "SUCCEEDED":
            # AD-9: the shared envelope + integrity + frozen-schema validation
            # ({} against a schema requiring "line" never adopts)
            latest = self._latest_attempt(record)
            violation = validate_gateway_result(
                result,
                invocation_id=invocation_id,
                attempt=int(latest.get("attempt") or 1) if latest else 1,
                schema_text=call.schema_text or None,
                # AD7-1: completion validates against the FROZEN call's
                # identity — the persisted identity of THIS invocation, the
                # configured identity only the fallback for a call that never
                # persisted one — so an A→B configuration change cannot fail
                # the honest A result (the replay already POSTs A)
                expected_policy_identity=frozen_policy_identity(self._db, invocation_id)
                or self._expected_policy_identity,
            )
            if violation is not None:
                self._record_under_lease(
                    ctx,
                    op,
                    self._result(op, ProviderOperationState.FAILED, error_code="INVALID_OUTPUT"),
                    invocation=(invocation_id, record, result, None),
                )
                raise LlmCallFailed("INVALID_OUTPUT")
            parsed = json.loads(result["structured_output_text"])
            self._record_under_lease(
                ctx,
                op,
                self._result(op, ProviderOperationState.SUCCEEDED, external_id=call.invocation_id),
                invocation=mirror,
            )
            return LlmDone(
                invocation_id=call.invocation_id,
                structured_output=parsed,
                structured_output_text=result["structured_output_text"],
                model_usage=result.get("model_usage") or {},
                cost_estimate_microusd=result.get("cost_estimate_microusd"),
                usage_unavailable=bool(result.get("usage_unavailable")),
            )
        if outcome in ("ISOLATION_UNAVAILABLE", "ISOLATION_VIOLATION"):
            # settle first (A0R-4/A0C-4), then block
            self._record_under_lease(
                ctx,
                op,
                self._result(op, ProviderOperationState.FAILED, error_code=outcome),
                invocation=mirror,
            )
            raise LlmBlocked(f"gateway outcome {outcome}")
        if outcome:
            self._record_under_lease(
                ctx,
                op,
                self._result(op, ProviderOperationState.FAILED, error_code=outcome),
                invocation=mirror,
            )
            raise LlmCallFailed(outcome)
        raise SchemaInvalid(f"unexpected gateway outcome {outcome!r}")  # pragma: no cover

    # -- §5.1: terminal replay --------------------------------------------------------------

    def _terminal_replay(self, call: FrozenLlmCall) -> LlmDone:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT structured_output_text, model_usage, cost_estimate_microusd, "
                "usage_unavailable FROM llm_invocations WHERE logical_call_id = %s",
                (call.logical_call_id,),
            )
        if row is None or row["structured_output_text"] is None:
            raise LlmNeedsReconciliation(
                call.invocation_id,
                "the operation is SUCCEEDED but no structured output was persisted",
            )
        return LlmDone(
            invocation_id=call.invocation_id,
            structured_output=json.loads(row["structured_output_text"]),
            structured_output_text=row["structured_output_text"],
            model_usage=row["model_usage"] or {},
            cost_estimate_microusd=row["cost_estimate_microusd"],
            usage_unavailable=bool(row["usage_unavailable"]),
        )

    # -- helpers ------------------------------------------------------------------------------

    def _result(
        self,
        op,
        state: ProviderOperationState,
        *,
        external_id: str | None = None,
        error_code: str | None = None,
        launched: bool | None = None,
        refusal_reason: str | None = None,
        retry_after_ms: int | None = None,
    ) -> ProviderOperationResult:
        return ProviderOperationResult(
            operation_id=op.operation_id,
            state=state,
            external_id=external_id or op.external_id,
            error_code=error_code,
            launched=launched,
            refusal_reason=refusal_reason,
            retry_after_ms=retry_after_ms,
            provenance=self._provenance,
        )

    def _clamp_retry(self, retry_at_ms: Any) -> int:
        """clamp(retry_at − now, 60 s, 6 h) as a duration (§5.1)."""
        return clamp_retry_ms(retry_at_ms, self._clock.now())

    def _failed_code(self, op) -> str:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT last_result->>'error_code' AS code FROM provider_operations WHERE id = %s",
                (op.operation_id,),
            )
        return str((row or {}).get("code") or "LLM_FAILED")

    def _bump_transport_failures(self, call: FrozenLlmCall) -> int:
        with self._db.transaction() as tx:
            row = tx.fetchone(
                "UPDATE llm_invocations SET transport_failures = transport_failures + 1 "
                "WHERE logical_call_id = %s RETURNING transport_failures",
                (call.logical_call_id,),
            )
        return int(row["transport_failures"]) if row else 1

    def _reset_transport_failures(self, call: FrozenLlmCall) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "UPDATE llm_invocations SET transport_failures = 0 WHERE logical_call_id = %s",
                (call.logical_call_id,),
            )


__all__ = [
    "DEADLINE_GRACE_S",
    "FrozenLlmCall",
    "GATEWAY_PROVIDER",
    "GatewayUnhealthy",
    "LlmCallFailed",
    "LlmCancelled",
    "LlmDone",
    "LlmNeedsReconciliation",
    "LlmRouteDisabled",
    "LlmStep",
    "LLM_NS",
    "MAX_TRANSPORT_FAILURES",
    "POLL_AFTER_MS",
    "require_llm_route",
]

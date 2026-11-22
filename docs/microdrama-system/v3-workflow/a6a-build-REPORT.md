# A6a build report — outbox fan-out, notification intents/attempts, the Dramabox Bot sender

**A6a: ALL PACKAGES DONE**

Base SHA (`git rev-parse HEAD` at start): `ec6b96ccc08cbfaae3d21970b733da7d1d81bf7f` (= the A4 verify-fix
head the launcher recorded; branch `feat/a6a-outbox`, worktree `.scratch/a6a-outbox`).

## Status

| Package | What | Commit | State |
|---------|------|--------|-------|
| P0 | `A6a-design-note.md` (this dir, main checkout; orchestrator commits) | — | done (~330 lines) |
| P1 | event registry + payload schemas (`contracts/v3.py`, examples, count pin) | `9b876ba` | done |
| P2 | migration 0040 + fan-out dispatcher + bot handler | `f70d330` (+`0ef4a6f`, `604b17e` lint followups) | done |
| P3 | sender: claim, send, outcome | `c8713cb` | done |
| P4 | recovery, ambiguous retry, backoff, dead letter + read | `4275d54` | done |
| P5 | messages, deep links, credentials, live switch | `ed6687b` | done |
| P6 | A-T13 end to end + V1-unchanged sweep | `37f19b4` | done |
| — | lock audit: notification leaf tables in the tracer's L2 family | `73cc485` | done |

## Resume here

Nothing left to resume: every package is committed, the final sweep is green end to end, and the
report is complete. For a future rebase the facts that matter: base `ec6b96c`; commits
`9b876ba` (P1), `f70d330`+`0ef4a6f`+`604b17e` (P2), `c8713cb` (P3), `4275d54` (P4),
`ed6687b` (P5), `37f19b4` (P6), `73cc485` (tracer LEAF). Red branches: `wip/a6a-p1-red` @
7911de6, `wip/a6a-p2-red` @ da215c3, `wip/a6a-p3-red` @ b204a99, `wip/a6a-p4-red`,
`wip/a6a-p5-red`, `wip/a6a-p6-red` @ 2815746.

## Final sweep (one pytest process per lane, offline env, CPUQuota 45%)

| Lane | Result |
|---|---|
| `tests/unit/contracts + scaffold + analytics + api` | 125 passed |
| `tests/unit/core` | 455 passed |
| `tests/unit/budget` | 237 passed |
| `tests/unit/community + editing + memberships` | 244 passed |
| `tests/unit/pipeline + publishing + qa + references + registry` | 936 passed |
| `tests/unit/rendering + research + review + story + testing_harness + test_lock_tracer.py` | 1113 passed |
| `tests/unit/llm + workers + core/test_core_outbox.py` (the V1 sweep) | 189 passed |
| `tests/integration/v3` (whole dir, tracer enforce, LEAF classification active) | 381 passed |
| `tests/contract` (whole dir) | 478 passed |
| `make lint` | clean (exit 0) |

No failure anywhere in the sweep. `tests/unit` total across the split lanes: **3299 passed**;
grand total with the v3 integration and contract lanes: **4158 passed**.

## Registry inventory (as built; the OQ-5 record for A6b)

Every registered event name → payload model (all `VersionedPayload`, `schema_version "1.0"`).
Registry: `NOTIFICATION_EVENT_SCHEMAS` in `src/microdrama/contracts/v3.py`;
`BOT_EVENT_TYPES` (12) vs `OPS_EDGE_EVENT_TYPES` (2, never notified).

| Event name | Payload model | Notes |
|---|---|---|
| `gate.waiting` | `GateWaitingPayload` | gate, activation_id, opened_at, revision |
| `picks.waiting` | `PicksWaitingPayload` | need ∈ {picks, voice_uploads}, pending_count |
| `review.ready` | `ReviewReadyPayload` | episode-scoped |
| `release.published` | `ReleasePublishedPayload` | platforms + post_ids ≥ 1 |
| `release.failed` | `ReleaseFailedPayload` | bounded reason |
| `release.partial` | `ReleasePartialPayload` | disjoint succeeded/failed ≥ 1 each |
| `track.wait_started` | `TrackWaitStartedPayload` | **dual shape** (GD2): per-job (season+track, DeferReason cause) or route (`scope='route:dramabox-llm'`, cause QUOTA_UNREADABLE\|PACE_WEEK, retry_at, edges='rising', jobless) |
| `track.blocked` | `TrackBlockedPayload` | blocked_kind + detail |
| `budget.threshold_reached` | `BudgetThresholdPayload` | integer threshold_pct 1..100, revision, committed/cap micro_usd; dedup per crossing = emitter duty |
| `buffer.low` | `BufferLowPayload` | OQ-5 trio (below) |
| `slo.below` | `SloBelowPayload` | OQ-5 trio (below) |
| `summary.daily` | `SummaryDailyPayload` | OQ-5 trio (below) |
| `ops.llm_route_paused` | `LlmRouteEdgePayload` | GD3; ops edge record, NOT a bot event |
| `ops.llm_route_resumed` | `LlmRouteEdgePayload` | GD3; never a notification |

**The A6b trio's accepted contract (OQ-5, N6R2-4)** — for the orchestrator to pin into the A6b note:

- Common fields (all three): `summary_date: str` (ISO `"YYYY-MM-DD"`, real calendar date — the
  claimed Bangkok date), `evaluated_at: UtcDateTime` (execution timestamp, injected clock),
  `season_ids: list[UUID]` ≥ 1 (reporting scope), `firing_id: UUID` (correlation identity — the
  `scheduler_firings` row), `link_path: str` 1..200 (deep-link input; the sender prefixes
  `notification_deep_link_base`). Integer-only everywhere (N6-5).
- `BufferLowPayload`: `days_ahead: int ≥ 0`, `target_days: int = 3`, `alert_below_days: int = 2`.
- `SloBelowPayload`: `approved_count: int ≥ 0`, `window_days: int ≥ 1`, `required_numerator = 5`,
  `required_denominator = 4` (below SLO iff `required_denominator × approved_count <
  required_numerator × window_days` — validated), `catchup_count: int ≥ 0 = 0`,
  `catchup_window_days: int = 2`.
- `SummaryDailyPayload`: `health: SchedulerHealthBlock` (`last_success_age_s: int|None` (None =
  never), `interval_s ≥ 1`, `healthy: bool`, `errors_24h ≥ 0`); `buffer: BufferBlock`;
  `slo: SloBlock`. **Unavailable-metric representation:** each block carries `available: bool`;
  its value fields are present **iff** available, and `reason: "GATE_INACTIVE"` is present **iff**
  unavailable (validators enforce both iff-relations). `BufferBlock` value field = `days_ahead`;
  `SloBlock` value fields = `approved_count`, `window_days`, `catchup_count` (rates/numerator/
  denominator always present).

## Shared-registry edits

- **P1** `src/microdrama/contracts/registry.py` — `V3_CORE_PAYLOADS` += 13 notification payload
  models (GateWaitingPayload, PicksWaitingPayload, ReviewReadyPayload, ReleasePublishedPayload,
  ReleaseFailedPayload, ReleasePartialPayload, TrackWaitStartedPayload, TrackBlockedPayload,
  BudgetThresholdPayload, BufferLowPayload, SloBelowPayload, SummaryDailyPayload,
  LlmRouteEdgePayload).
- **P1** `src/microdrama/contracts/examples.py` — 13 builders + 2 extra variants
  (`TrackWaitStartedPayload__per_job`) in `V3_VALID_BUILDERS`; 15 invalid cases in `invalid_cases()`.
- **P1** `tests/contract/contracts/test_generated_contracts.py:31` — `len(CORE_PAYLOADS)` 62 → **75**.
- **P1** `src/microdrama/contracts/__init__.py` + `contracts/VERSION` — CONTRACT_VERSION 2.17.0 →
  **2.18.0**; regenerated committed schemas via `make contracts` (127 schemas).
- **P1** `tests/contract/contracts/test_generated_contracts.py` — the count pin (62 → 75) AND the
  version literal in `test_version_file` (2.17.0 → 2.18.0; it failed the first contract-lane run
  before the edit).
- **P2** migration version-head pins: `tests/integration/persistence/test_migrations.py`
  (EXPECTED_TABLES + 3 list literals + the populated-upgrade assertion + **5 further single-line
  `migrate(dsn) == [...]` assertions** at lines 669/852/1052/1229/1488 that all mean "to head"),
  `tests/integration/persistence/test_t045_finality_migration.py` (2 lists),
  `tests/integration/persistence/test_season_owner_migration.py` (1 list).
- **P6** `tests/lock_tracer.py` — `notification_intents` / `notification_attempts` added to
  `TABLE_RANKS` as LEAF (commit `73cc485`), implementing LOCK-ORDER §4's L2 row as an enforced
  rule. **No waiver/defect entry was added anywhere.**
- `test_job_specs`: **no edit** (A6a adds no job types — the sender is a process).

## V1 unchanged proofs

- `tests/unit/core/test_core_outbox.py` — **unedited** (empty `git diff HEAD`), green in every
  targeted run and in the final `tests/unit/core` sweep (455 passed).
- `tests/unit/llm/test_llm_cancellation.py` — unedited, green (A0's `route_llm_cancel` publish
  flow untouched; the composed app declares it via `publish_consumers`).
- `tests/contract/core/test_core_public_surface.py` — unedited, green (the dispatcher's
  `transport`/`publish` keyword-only pins hold; the new `handlers` keyword is additive).
- `tests/unit/workers/` — unedited, 189 passed with the outbox/llm lanes.
- No V1 table, lane, job spec, schedule or composition changed; `test_job_specs` untouched.

## Deviations

1. **Design note location of the 429-retry magnitude cap**: none taken — 429 `retry_after` is
   honoured exactly (spec §8.3); boundedness comes from `max_attempts` dead-lettering. As the
   note's open question 1 records, a cap knob can come later.
2. **`render_message` signature**: takes `(event_type, payload)` rather than a `DomainEvent` —
   the sender has the payload dict from the claim; reconstructing a full event object would be
   fragile ceremony. Note §7 describes rendering "over the P1 schemas", which this preserves.
3. **P2 lint followup commits** (`0ef4a6f`, `604b17e`): the P2 feat commit landed with a lint
   error because `make lint | tail` masked the exit code; fixed forward, never amended. All
   later commits ran `make lint` unmasked.

## Findings

1. **A5 (builds in parallel): the Home dead-letter surface.** A6a exposes
   `notifications.service.list_dead_letters(db, *, channel, limit) -> list[DeadLetterView]`
   (fields: intent/event ids, event_type, channel, dead_letter_reason, attempts_used,
   ambiguous_retries_used, possible_duplicate_used, last_error_kind, created_at,
   dead_lettered_at). A5's Home and recovery screens should render it; nothing else is needed
   from A6a for that row (spec §8.3 "shown on Home").
2. **The brief's chat-ID path does not exist on this host.** The brief names
   `/root/AIVORA/drama-box/dramabox-bot.chat_id`; the real file (DECISIONS 11 Nov) is
   `/root/.secrets/drama-box/dramabox-bot.chat_id` (0600, 9 bytes — unread, never printed).
   Settings default to the DECISIONS path; both paths are Settings-overridable. If the
   operator wants the file at the brief's path, that is a move outside this build.
3. **A0 observation (no action requested)**: the outbox dispatcher's publish callable runs
   inside the dispatch transaction, so A0's `route_llm_cancel` POSTs to the gateway inside it
   today. The fan-out preserves this byte-for-byte (handlers likewise run in that transaction,
   as §8.1 demands). G's "no HTTP inside a transaction" rule is scoped to G's scheduler ticks;
   if the orchestrator wants the gateway POST moved out of the dispatch transaction, that is
   an A0-scoped redesign, not an A6a fix.
4. **`md_forbid_non_integer_numbers` cannot fire on the 0040 tables at runtime** — both tables
   are SQL-integer columns with no jsonb, and a fractional parameter is rounded by the
   assignment cast before any trigger sees it. The guard is attached (catalog-proof in the
   migration test); the runtime float probe of A3's fence style is not applicable. Recorded in
   `test_a6a_0040_notifications_upgrade`.

## Pending-ruling items

- **LOCK-ORDER v1.4 proposal (one row)**: record the notification leaf tables inside §4's L2
  family in LOCK-ORDER.md itself ("outbox advisory → domain_events rows → notification
  intent/attempt rows; inserts and the sender's single-table claim/outcome updates only").
  The build already classifies them as LEAF in the tracer (`73cc485`), so enforcement matches
  the proposal; the markdown row is the orchestrator's to add (A6a never edits LOCK-ORDER.md).
- **Dead-letter paging/filters for A5's Home**: `list_dead_letters` ships a `limit` only; if
  A5 needs paging or per-channel filtering, that is an A5-side request to re-open the read.

## Final message

- **P0** `A6a-design-note.md` (this dir, main checkout) — the normative design written before
  any code: fan-out API, registry, DDL, claim protocol, outcome state machine, sender process,
  messages/credentials/live switch, the lock audit, the A-T13-mapped test plan.
- **P1** `9b876ba` — the event registry: 14 names (12 bot + 2 GD3 ops edges), GD2's dual-shape
  `track.wait_started`, the A6b trio's complete integer-only contract (OQ-5 record above);
  `len(CORE_PAYLOADS)` 62 → 75; contracts 2.18.0 regenerated. 19 tests.
- **P2** `f70d330` (+`0ef4a6f`, `604b17e`) — migration 0040 (`notification_intents` /
  `notification_attempts`, guarded; terminal rows final; the one-flagged-retry partial unique
  index), the dispatcher's frozen handler list with V1 partial-failure semantics, the bot
  handler (dedupe + no backfill), the required-consumers composition. 27 tests.
- **P3** `c8713cb` — the sender: SKIP LOCKED claim with a compare-and-set belt, send committed
  outside any transaction, §8.3's outcome table row by row, concurrent senders → exactly one
  send, crash-before-send leaves a visible CLAIMED row. 11 tests.
- **P4** `4275d54` — recovery (unfinished CLAIMED → AMBIGUOUS), the globally counted single
  flagged retry, persisted backoff honoured across restarts (no transaction held across the
  process-side wait, proven via `pg_stat_activity`), the visible dead letter + `list_dead_letters`
  for A5's Home, late-outcome rescue. 8 tests.
- **P5** `ed6687b` — per-event messages with exactly one deep link and zero approval
  affordances (the live wire body provably has no `reply_markup`), FILE credentials with named
  path-only errors, the fake default + the public-effect switch (OFFLINE_MOCK refuses at
  Settings AND factory), `python -m microdrama.notifications` with A6c's hook. 10 tests.
- **P6** `37f19b4` — A-T13 in full through the real composed app: one named test per clause
  (both crash points, concurrent senders, both restart clauses, dead letter, no backfill, no
  approval path including the no-ingress proof) + the V1-semantics proof; V1 suites 189 passed
  unedited.
- **Lock audit** `73cc485` — the notification tables join the tracer's L2 LEAF family (LOCK-ORDER
  §4 as an enforced rule; no waiver entries; the v1.4 markdown row is the pending ruling above).

Final counts: `tests/unit` 3299 passed (split lanes) · `tests/integration/v3` 381 passed ·
`tests/contract` 478 passed · `make lint` clean — 4158 tests green at `73cc485`.

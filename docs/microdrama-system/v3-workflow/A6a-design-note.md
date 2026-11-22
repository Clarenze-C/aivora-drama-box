# A6a design note: outbox fan-out, notification intents/attempts, the Dramabox Bot sender

Written with the diff (phase-A spec §10, A6a row). Base: A4 head `ec6b96c` (branch `feat/a6a-outbox`).
Sources: phase-A spec §4, §6, §8, §11 A-T13; SPEC-v3 §3.3, §15.1 V3-AT-16, §12.5 (via §10.6), §19.1;
REQUIREMENTS R-11.6; DECISIONS 11 Nov (bot token/chat FILE credentials, Q7); G's GD2/GD3 (phase-G §2.2,
phase-g-v05 report item 2); A6b note §4 (OQ-5, N6R2-4) and §6 (integer metrics); LOCK-ORDER v1.3.

Migration tail at base: `0036_v3_amendments.sql`. **A6a owns 0040–0049; this note uses exactly one:
`0040_v3_notifications.sql`** (`notification_intents`, `notification_attempts`).

## 1. What A6a is

The **delivery chain** only: fan-out → intents → sender → Telegram-shaped transport → outcomes →
dead letter. A6a is **not** an emitter: B–G append their events through `append_event`; A6b emits the
summary trio; A6a registers schemas and delivers. In phase A no §8.4 emitter exists, so tests synthesise
events through `append_event`. **Send-only**: no webhook, no `getUpdates`, no command handling — nothing
listens to replies (part of the no-approval proof). No new queue lanes (spec §4): the sender is a process
like the scheduler, never a job type. The production composition flag is A6c's; A6a ships the offline
default and an explicit not-yet hook (§6).

## 2. The fan-out API (spec §8.1)

`core/events.py` grows one handler protocol, kept V1-byte-compatible:

- `OutboxHandler`: `.consumer_name: str` (unique per dispatcher) and `.handle(tx, event) -> None`.
  **The handler receives the caller's transaction** — it never opens its own inside the dispatch
  transaction.
- `OutboxDispatcher.__init__(db, *, transport, publish, handlers=())` — `handlers` is a new
  keyword-only parameter defaulting to an empty tuple, so every existing construction
  (`publish=route_llm_cancel(...)` in A0's tests included) is unchanged. `register_handler(h)` adds
  one handler before freezing; duplicate `consumer_name` on one dispatcher is a `Conflict`.
- **Freeze:** the list is fixed at composition. Passing `handlers` in the constructor freezes
  immediately; `freeze()` freezes explicitly (what the composition helper calls);
  `dispatch_pending()` also freezes on first call as a safety net. `register_handler` after freeze
  raises `Conflict("outbox handler list is frozen at composition")`.
- **Per event, inside the dispatch transaction, in order:** re-check the `event_dispatches` row →
  `publish(event)` (the V1 callable, unchanged position) → each handler's `handle(tx, event)` in
  registration order → insert `event_dispatches`. The dispatch row is written only after every
  handler succeeded, so a failing event is never marked dispatched.
- **Partial-failure semantics (A-T13's pre-registration/crash reasoning):** identical to V1's — a raise
  from `publish` or any handler breaks the loop, the transaction **commits** earlier progress (earlier
  events fully dispatched; the failing event's earlier-handler effects included), the failing event
  stays pending, and the exception is re-raised after commit. With N handlers, handler 1's intent
  insert may commit while handler 2 raises; on re-dispatch idempotence comes from `consume_once` and
  the `(event_id, channel)` unique constraint (handler 1 re-runs as a no-op). This is at-least-once
  with consumer dedupe — the existing module contract.
- **No backfill:** an event with an existing `event_dispatches` row is never re-fetched (the
  `NOT EXISTS` filter), so an event dispatched before a handler was registered never reaches it. This
  is the required behaviour, not a gap.
- **Irrelevant event types are ignored** by each handler itself (the bot handler checks the registry,
  §3); the dispatcher never filters.

**Required consumers (spec §8.1 "every production dispatcher registers the required consumers").**
`notifications/composition.py` owns the expression:

- `REQUIRED_CONSUMERS = ("llm_gateway_cancel", "dramabox_bot")`.
- `build_v3_dispatcher(db, *, transport, publish, publish_consumers=(), handlers=())` builds the
  dispatcher with `handlers`, asserts every required consumer is present either as a registered
  handler's `consumer_name` or in `publish_consumers` (the names the composition's publish callable
  covers — A0's `route_llm_cancel` stays a publish wrapper, byte-identical flow), and freezes. A
  missing consumer is a `PolicyDenied` naming the missing set — composition time, not first send.
- The offline composed test app uses `publish=route_llm_cancel(fake_gateway, noop)` declared as
  `publish_consumers=("llm_gateway_cancel",)` plus the bot handler. A6c's production wiring reuses
  this one builder.

## 3. The event registry (spec §8.4; GD2; GD3; OQ-5)

`contracts/v3.py` grows the payload models and the name→schema registry. All numbers are integers
(N6-5; enforced by the persistence guards on the payload's canonical JSON). Every model follows the
`VersionedPayload` conventions (`schema_version` literal "1.0", closed, frozen); examples land in
`contracts/examples.py` (`V3_VALID_BUILDERS` + `invalid_cases`), and the registry feeds
`V3_CORE_PAYLOADS` (the `len(CORE_PAYLOADS)` pin bumps 62 → 75).

**`NOTIFICATION_EVENT_SCHEMAS`** maps each registered name to its payload model;
**`BOT_EVENT_TYPES`** is the 12-name bot subset the handler delivers; **`OPS_EDGE_EVENT_TYPES`** the
two G edge records (registered, never notified — the bot handler ignores them; `ops.llm_route_resumed`
is never a notification).

| Name | Payload model | Shape (beyond the common `schema_version`) |
|------|---------------|--------------------------------------------|
| `gate.waiting` | `GateWaitingPayload` | `season_id: UUID`, `episode_id/extension_id: UUID\|None`, `gate: GateType`, `activation_id: UUID`, `opened_at: UtcDateTime`, `revision: int≥0` |
| `picks.waiting` | `PicksWaitingPayload` | `season_id`, `episode_id\|None`, `need: "picks"\|"voice_uploads"`, `pending_count: int≥0`, `due_at: UtcDateTime\|None`, `detail: str ≤500` |
| `review.ready` | `ReviewReadyPayload` | `season_id`, `episode_id: UUID`, `gate: GateType`, `ready_at: UtcDateTime` |
| `release.published` | `ReleasePublishedPayload` | `season_id`, `episode_id`, `platforms: [str] ≥1`, `post_ids: [UUID] ≥1`, `published_at: UtcDateTime` |
| `release.failed` | `ReleaseFailedPayload` | `season_id`, `episode_id\|None`, `platform: str\|None`, `reason: str 1..2000`, `job_id: UUID\|None`, `failed_at: UtcDateTime` |
| `release.partial` | `ReleasePartialPayload` | `season_id`, `episode_id`, `succeeded_platforms` and `failed_platforms: [str] ≥1` (disjoint, both nonempty), `post_ids: [UUID]`, `partial_at: UtcDateTime` |
| `track.wait_started` | `TrackWaitStartedPayload` | dual shape — see below |
| `track.blocked` | `TrackBlockedPayload` | `season_id`, `episode_id/extension_id: UUID\|None`, `track: "planning"\|"production"\|"release"`, `blocked_kind: str ≤60`, `detail: str 1..2000`, `job_id: UUID\|None`, `blocked_at: UtcDateTime` |
| `budget.threshold_reached` | `BudgetThresholdPayload` | `threshold_pct: int 1..100`, `season_id`, `episode_id\|None`, `revision: int≥0`, `committed_micro_usd: int≥0`, `cap_micro_usd: int≥0`, `crossed_at: UtcDateTime` |
| `buffer.low` | `BufferLowPayload` | OQ-5 trio — see below |
| `slo.below` | `SloBelowPayload` | OQ-5 trio — see below |
| `summary.daily` | `SummaryDailyPayload` | OQ-5 trio — see below |
| `ops.llm_route_paused` / `ops.llm_route_resumed` | `LlmRouteEdgePayload` | `route: str 1..60`, `cause: "QUOTA_UNREADABLE"\|"PACE_WEEK"\|None`, `retry_at: UtcDateTime\|None`, `probe: {readable: bool, read_at: UtcDateTime, week_bp_per_day_left: int\|None, error: str\|None ≤500}` |

**GD2 — `track.wait_started` dual shape (one model, one name; no new event name):**
- *per-job (A's own shape):* `season_id` + `track` required, `episode_id/extension_id/job_id/revision`
  optional, `cause` in A0's `DeferReason` vocabulary (`QUOTA_5H`, `PACE_WEEK`, `QUOTA_UNREADABLE`,
  `CONCURRENCY`, `BUDGET`, … as strings), `edges` must be absent.
- *scope-level jobless variant:* `scope="route:dramabox-llm"`, `cause` in
  {`QUOTA_UNREADABLE`, `PACE_WEEK`}, `retry_at`, `edges="rising"`; `season_id`, `episode_id`,
  `extension_id`, `track`, `job_id` must all be absent (a wrong-scope mashup is refused).
- A `model_validator` enforces exactly-one-shape: `scope` set ⇔ the route variant.

**OQ-5 — the A6b trio's accepted contract** (recorded verbatim in the build report for the
orchestrator to pin into the A6b note; identifiers = model name + `schema_version "1.0"`):

- Common to all three: `summary_date: str "YYYY-MM-DD"` (claimed Bangkok date), `evaluated_at:
  UtcDateTime` (execution timestamp — derived from the injected clock, never SQL `now()`),
  `season_ids: [UUID] ≥1` (reporting scope: the non-cancelled V3 seasons the claim covers),
  `firing_id: UUID` (correlation identity — the `scheduler_firings` row), `link_path: str ≤200`
  (deep-link input; the renderer prefixes the configurable base URL).
- `BufferLowPayload`: `days_ahead: int≥0`, `target_days: int=3`, `alert_below_days: int=2` (fires iff
  `days_ahead < alert_below_days`; A6b's query owns the number).
- `SloBelowPayload`: `approved_count: int≥0`, `window_days: int≥1`, `required_numerator: int=5`,
  `required_denominator: int=4` (below SLO iff `required_denominator × approved_count <
  required_numerator × window_days` — cross-multiplied, no division; the validator asserts it),
  `catchup_count: int≥0`, `catchup_window_days: int=2`.
- `SummaryDailyPayload`: three closed blocks, each carrying its own availability —
  `health: {last_success_age_s: int≥0|None (None = never succeeded), interval_s: int≥1, healthy: bool,
  errors_24h: int≥0}`; `buffer: {available: bool, days_ahead: int≥0|None, target_days: int=3,
  alert_below_days: int=2, reason: "GATE_INACTIVE"|None}` with `days_ahead` present iff available and
  `reason` present iff not (the **unavailable-metric representation**); `slo` same shape with
  `approved_count/window_days/required_numerator/required_denominator/catchup_count/catchup_window_days`
  replacing `days_ahead`.

**Emitter duties the chain does not take over:** dedup-per-crossing (`budget.threshold_reached`) and
one-event-per-episode (GD2's route variant) are the **emitter's** unique-event-identity duty; the chain
delivers each committed event exactly once per channel. Blocks stay nested (not registered top-level):
13 new registered models (12 bot payloads + the shared `LlmRouteEdgePayload`).

## 4. DDL — migration `0040_v3_notifications.sql`

Guarded per A1 §2 (0036 style): `md_immutable_columns`, `md_forbid_non_integer_numbers`, statement
TRUNCATE refusal (0026-style DO loop over both tables), integer-only numbers everywhere.

```sql
CREATE TABLE notification_intents (
  id uuid PRIMARY KEY,
  schema_version text NOT NULL DEFAULT '1.0',
  event_id uuid NOT NULL REFERENCES domain_events(event_id),
  channel text NOT NULL CHECK (channel IN ('telegram')),
  state text NOT NULL CHECK (state IN ('PENDING','SENDING','DELIVERED','DEAD_LETTER')),
  attempts_used integer NOT NULL DEFAULT 0 CHECK (attempts_used >= 0),
  ambiguous_retries_used integer NOT NULL DEFAULT 0 CHECK (ambiguous_retries_used IN (0,1)),
  next_attempt_at timestamptz,          -- persisted backoff; NULL = due immediately
  last_error_kind text,
  dead_letter_reason text,
  delivered_message_id bigint,
  delivered_at timestamptz,
  dead_lettered_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((state = 'DELIVERED') = (delivered_at IS NOT NULL)),
  CHECK ((state = 'DEAD_LETTER') = (dead_lettered_at IS NOT NULL)),
  UNIQUE (event_id, channel)            -- exactly one intent per event per channel
);
```
- `md_immutable_columns('schema_version','event_id','channel','created_at')`; the state machine
  (`state`, `attempts_used`, `ambiguous_retries_used`, `next_attempt_at`, `last_error_kind`,
  `dead_letter_reason`, `delivered_message_id`, `delivered_at`, `dead_lettered_at`, `updated_at`)
  is the sender's to mutate — **a trigger forbids any UPDATE of a terminal row** (`DELIVERED` or
  `DEAD_LETTER`): the intent stops visibly and is never quietly rewritten.
- Partial unique: `CREATE UNIQUE INDEX notification_attempts_one_duplicate ON
  notification_attempts (intent_id) WHERE possible_duplicate` — the **one** ambiguous retry is
  counted globally per intent by the schema itself.

```sql
CREATE TABLE notification_attempts (
  id uuid PRIMARY KEY,
  schema_version text NOT NULL DEFAULT '1.0',
  intent_id uuid NOT NULL REFERENCES notification_intents(id),
  attempt_no integer NOT NULL CHECK (attempt_no >= 1),
  state text NOT NULL CHECK (state IN ('CLAIMED','DELIVERED','NOT_SENT','FAILED_PERMANENT','AMBIGUOUS')),
  possible_duplicate boolean NOT NULL DEFAULT FALSE,
  provider_message_id bigint,
  error_kind text,                      -- TIMEOUT | HTTP_5XX | HTTP_4XX | RATE_LIMITLED→RATE_LIMIT
                                         -- | MALFORMED | UNFINISHED_AT_RECOVERY | RENDER_INVALID | ''
  error_detail text,
  retry_after_seconds integer,
  claimed_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  outcome_at timestamptz,
  CHECK ((state = 'CLAIMED') = (outcome_at IS NULL)),
  CHECK (state <> 'CLAIMED' OR sent_at IS NULL),
  UNIQUE (intent_id, attempt_no)
);
```
- `md_immutable_columns('schema_version','intent_id','attempt_no','possible_duplicate','claimed_at')`;
  **an outcome is final**: a trigger forbids UPDATE when `OLD.outcome_at IS NOT NULL`. The only legal
  transition is `CLAIMED` → one outcome row-write.
- A BEFORE INSERT trigger proves the flag from history: `possible_duplicate` requires an earlier
  `AMBIGUOUS` attempt of the same intent.
- Indexes: `notification_intents_due_idx ON notification_intents (channel, state, next_attempt_at)`;
  the UNIQUE covers event lookup; attempts are covered by `(intent_id, attempt_no)`.

A-T16 maintenance: the version-head lists in `test_migrations.py` (EXPECTED_TABLES + 3 literals + the
populated-upgrade assertion), `test_t045_finality_migration.py`, `test_season_owner_migration.py`
(Shared-registry edits, listed in the report).

## 5. The claim protocol (spec §8.2) and the outcome table (§8.3)

**Claim — atomic, concurrent senders never double-send.** One transaction:
1. `SELECT … FROM notification_intents WHERE channel=%s AND state='PENDING' AND (next_attempt_at IS
   NULL OR next_attempt_at <= %s) ORDER BY next_attempt_at NULLS FIRST, created_at LIMIT 1 FOR UPDATE
   SKIP LOCKED` (LO-4). A second sender's scan skips the locked row; after the claim commits the row
   is `SENDING` and no longer matches the filter — both doors shut.
2. `attempt_no = max(attempt_no)+1` for the intent; `possible_duplicate = (ambiguous_retries_used >= 1)`.
3. INSERT the attempt row `CLAIMED`; **compare-and-set** `UPDATE notification_intents SET
   state='SENDING', attempts_used = attempts_used + 1 … WHERE id=%s AND state='PENDING'` (rowcount 0 ⇒
   abort — the belt under SKIP LOCKED).
4. **COMMIT.** The `CLAIMED` row is durable before any send.

**Send — outside any transaction.** `transport.send(text, link)` with a **10 s timeout**
(`notification_send_timeout_s`, default 10). Normal `Exception`s map to outcomes (below);
`BaseException` (a crash/kill) escapes — no outcome row, which is exactly the boundary recovery owns.

**Outcome — one transaction per attempt.** `UPDATE notification_attempts SET state=…,
provider_message_id=…, sent_at=…, outcome_at=… WHERE id=%s AND state='CLAIMED'` plus the intent
transition, per §8.3:

| Transport result | Attempt | Intent |
|------------------|---------|--------|
| `ok:true` + `message_id` | `DELIVERED` (id recorded) | `DELIVERED`, `delivered_message_id`, `delivered_at` |
| 429 + `retry_after` | `NOT_SENT`, `retry_after_seconds` recorded | `PENDING`, `next_attempt_at = now + retry_after` (honoured as given); if `attempts_used >= max_attempts` → `DEAD_LETTER('ATTEMPTS_EXHAUSTED')` |
| other 4xx | `FAILED_PERMANENT` | `DEAD_LETTER('PERMANENT_4XX')` |
| 5xx, timeout, malformed, connection error | `AMBIGUOUS` | one retry: `ambiguous_retries_used 0→1`, `PENDING`, `next_attempt_at = now + ambiguous_retry_delay_s` (default 60 s) — **the next attempt is flagged `possible_duplicate`**; already used → `DEAD_LETTER('AMBIGUOUS_RETRY_EXHAUSTED')` |

- `max_attempts` (`notification_max_attempts`, default 8) bounds 429/backoff attempts; a
  pre-claim sweep dead-letters `PENDING` intents whose `attempts_used` already reached it
  (`DEAD_LETTER('ATTEMPTS_EXHAUSTED')`) — nothing waits forever.
- **Recovery pass** (every tick, before claiming): every attempt still `CLAIMED` with
  `claimed_at <= now − visibility_s` (`notification_claim_visibility_s`, default 60 > the 10 s timeout,
  so a live sender is never stolen from) → attempt `AMBIGUOUS('UNFINISHED_AT_RECOVERY')`, intent per
  the AMBIGUOUS row above. Tests inject the clock/visibility.
- **Late outcome after recovery** (a SIGSTOP'd sender wakes): the attempt row is final, so the late
  result is applied to the intent only — `DELIVERED` rescues it (`DELIVERED` + id; the flagged retry,
  if it already fired, stays flagged — the duplicate is visible, never silent); any other late result
  is recorded as `last_error_kind='LATE_OUTCOME_DROPPED'` and changes nothing. Unreachable with
  visibility 60 s > timeout 10 s unless a process stalls; handled deterministically anyway.
- **The sender never sleeps inside a transaction.** The wait is process-side (`run()`'s sleep between
  ticks), reading persisted `next_attempt_at`; a tick with nothing due takes no send action at all.

## 6. The sender process

`notifications/` package: `handler.py` (bot handler), `sender.py` (claim/send/outcome/recovery/sweep +
tick), `transport.py` (fake + live), `messages.py` (rendering), `credentials.py` (FILE loader),
`service.py` (dead-letter read), `composition.py` (§2), `__main__.py` (entry).

- **Bot handler** (`consumer_name='dramabox_bot'`): irrelevant types (not in `BOT_EVENT_TYPES`)
  return; `consume_once(tx, 'dramabox_bot', event_id)` first (False ⇒ replay no-op); then
  `INSERT INTO notification_intents (event_id, channel, state='PENDING') ON CONFLICT (event_id,
  channel) DO NOTHING`. No payload validation at dispatch (a malformed payload must not poison the
  outbox head); the sender classifies a render failure as `FAILED_PERMANENT('RENDER_INVALID')` —
  nothing was sent, the defect is deterministic → dead letter, visible.
- **Tick:** sweep exhausted budgets → recovery pass → claim due intents (bounded batch, 50) → send →
  persist outcome, each send outside any transaction. `run(interval_s, sleep_fn, should_run)` is the
  process loop; `sleep_fn` is injected (tests probe it).
- **Entry point** `python -m microdrama.notifications`: `--once` (one tick, exit) or
  `--interval`; reads `MICRODRAMA_DATABASE_URL`, migrates, builds the **offline composition by
  default** (fake transport — no credential read, no network). `build_sender(settings, db, *,
  composition="offline")`: `"offline"` → fake transport; `"production"` →
  `NotAvailable` until A6c wires it (the explicit hook A6c replaces).
- **Dead-letter read** (`service.py`): `list_dead_letters(db, *, channel, limit)` →
  `DeadLetterView(intent_id, event_id, event_type, channel, dead_letter_reason, attempts_used,
  last_error_kind, created_at, dead_lettered_at, possible_duplicate_used)` — the query/helper A5's
  Home and recovery screens list (A5 builds the UI; finding filed).

## 7. Messages, deep links, credentials, the live switch (spec §8.5)

- **Rendering** (`messages.py`): every `BOT_EVENT_TYPES` event renders `{text, link}` — a compact
  English title line (event-kind + scope identity), one detail line, and **exactly one deep link** on
  the configurable base (`notification_deep_link_base`, default `https://dramabox.aivora.agency`):
  per-event paths from the payload (`gate.waiting` → `/gates/{activation_id}`; episode events →
  `/episodes/{episode_id}`; season events → `/seasons/{season_id}`; the trio → the payload's
  `link_path`). Ops edge events render nothing (not bot events).
- **No approval actions, anywhere.** The transport sends plain `sendMessage` with text only: no
  `reply_markup`, no inline keyboards, no callback data, no `force_reply` — structurally impossible
  through this transport, and tested. No ingress exists, so a reply reaches nothing.
- **Credentials** (`credentials.py`): token at `/root/.secrets/drama-box/dramabox-bot.token`, chat ID
  at `/root/.secrets/drama-box/dramabox-bot.chat_id` (DECISIONS 11 Nov; Settings-overridable paths).
  Read at runtime, FILE only — never env, never committed, **never logged and never raised**: the
  loader's errors name the missing *path* only; the live transport scrubs the token from every error
  string it can produce (the URL is built, never interpolated into a message). Loading happens only
  when the live transport is selected. (The build brief's chat-ID path
  `/root/AIVORA/drama-box/dramabox-bot.chat_id` does not exist on this host — finding in the report.)
- **Fake transport default; live needs the public-effect switch.** `Settings` grows
  `notification_transport: "fake"|"telegram"` (default `"fake"`) and the numeric/base parameters of
  §5–§7. A Settings validator (A0D's precedent) refuses `notification_transport="telegram"` unless
  the mode allows `PUBLIC_ACTION` **and** `public_actions_enabled` — so `OFFLINE_MOCK` refuses it at
  construction with a named error, and `TelegramTransport.build(settings, …)` re-checks
  `assert_effect_allowed(PUBLIC_ACTION, "telegram sendMessage")`. The build never constructs the live
  transport against a real network (the suite's offline network guard enforces loopback-only anyway).

## 8. V1 unchanged

- `OutboxDispatcher(db, transport=…, publish=…)` construction and `dispatch_pending` behaviour with no
  handlers are byte-identical; `tests/unit/core/test_core_outbox.py` and
  `tests/unit/llm/test_llm_cancellation.py` stay green **unedited**.
- `test_core_public_surface.py` pins only that `transport`/`publish` are keyword-only — the added
  optional `handlers` keyword keeps it green.
- No V1 table, lane, job spec, or schedule changes; `test_job_specs` untouched (no new job types).

## 9. Lock order (LOCK-ORDER v1.3; audit of every A6a transaction)

All A6a transactions stay in the §4 **L2 leaf family** ("outbox advisory → `domain_events` rows;
A6a adds intent / attempt inserts only") or are single-table leaf work on the new tables:

| Transaction | Locks, in order | Audit |
|---|---|---|
| Dispatch fan-out (existing tx, grown) | `advisory:int` outbox key (LEAF) → `domain_events` FOR UPDATE (LEAF) → `event_dispatches`/`event_consumptions` inserts → `notification_intents` insert (new-table leaf) | conforms — leaf family, no ranked acquisition anywhere |
| Bot handler (inside the dispatch tx) | `consume_once` insert + intent insert | inserts only, same leaf tx |
| Claim | `notification_intents` FOR UPDATE **SKIP LOCKED** (LO-4, leaf/unranked) → attempt INSERT → intent UPDATE (own locked row, LO-8) | conforms |
| Outcome / late outcome / recovery / sweep | attempt UPDATE (`WHERE state='CLAIMED'`, own claimed row) → intent UPDATE | single new-table family, no other lock |
| Sender loop | no transaction is open across a send or a wait (§5) | conforms by construction |

The tracer already maps the outbox advisory to `advisory:int` (LEAF) and `domain_events` to LEAF;
`notification_intents`/`notification_attempts` are unranked today. **v1.4 proposal (report, not an
edit):** add both to the tracer's `TABLE_RANKS` as LEAF so the §4 L2 row is *enforced* (a ranked
acquisition after an intent insert would fail). A6a's build adds exactly that tracer row and lists it
under Shared-registry edits; **no waiver entry of any kind is added** — a blanket tracer registry
entry would be a defect.

## 10. Test plan (test → A-T13 clause)

| File | Proves | A-T13 clause |
|------|--------|--------------|
| `tests/unit/contracts/test_v3_notification_events.py` | every registered name resolves; valid/invalid examples; GD2 variant beside per-job shape; wrong-scope mashup refused; ops-edge optional fields; trio blocks incl. unavailable-metric + deep-link inputs | exactly-once per registered event (registry half) |
| `tests/integration/v3/test_outbox_fanout.py` | N handlers in one dispatch tx; handler-2 raise ⇒ event pending, handler-1 effect idempotent on re-dispatch; bot dedupe on re-dispatch; **no backfill**; freeze raises; `test_core_outbox.py` green unedited | pre-registration events not sent; dedup half of exactly-once |
| `tests/integration/v3/test_notification_sender.py` | ok→DELIVERED+id; 429→NOT_SENT+persisted retry timestamp; other 4xx→FAILED_PERMANENT+dead letter; 5xx/timeout/malformed→AMBIGUOUS; **concurrent senders** (two pools, one intent, exactly one send); **crash before send** (CLAIMED committed, no call) | concurrent senders; crash before send; the outcome table |
| `tests/integration/v3/test_notification_recovery.py` | **crash after send before outcome** (fake delivered; retry flagged `possible_duplicate`; first attempt retained AMBIGUOUS; both deliveries visible in the transport log); **restart during ambiguous retry** (no second retry — global count holds); **restart during backoff** (nothing sent before `retry_at`; no transaction held across the wait — probed via `pg_stat_activity` inside the injected sleep); dead letter after the limit, listed by the read; late-outcome rescue | the two crash/restart clauses; restart during backoff; dead letter |
| `tests/integration/v3/test_notification_messages.py` | every bot event renders exactly one deep link, zero approval affordances (no `reply_markup` in any request); ops edge renders nothing; missing credentials file = named startup error; live send refused offline (Settings + transport factory) | no approval path; §8.5 |
| `tests/integration/v3/test_a6a_at13.py` | one named test per clause through the real composed app (real dispatcher, real sender loop, fake transport, crash injection at each boundary); the no-ingress proof (no webhook/getUpdates surface exists — assert the app exposes no such route/call) | all clauses |
| V1 sweep (P6) | `tests/unit/core/test_core_outbox.py`, `tests/unit/llm/`, the queue/runtime lanes unedited + green | V1 unchanged |

## 11. Open questions (conservative reading taken, never blocking)

1. **429 `retry_after` magnitude** — honoured exactly as given (spec: "retry at that time"); a
   hostile/huge value is bounded in practice by `max_attempts` dead-lettering. A cap is a later
   Settings knob if operations want one.
2. **Ambiguous-retry delay** — spec names no number; 60 s default (`notification_ambiguous_retry_delay_s`),
   conservative (long enough for Telegram-side settle, short enough for a 09:00 summary to matter).
3. **Crash-after-send message identity** — a send whose response was never persisted is unknowable;
   the attempt stays `AMBIGUOUS` with no id, the flagged retry records its own id, and the transport
   log keeps both deliveries visible. Nothing is silently duplicated (A-T13's "named, visible state").
4. **Message language** — English (operator logs are English); Thai is a later content decision.
5. **Render failure classification** — `FAILED_PERMANENT('RENDER_INVALID')` (nothing was sent; the
   defect is deterministic). §8.3's "malformed" ambiguity is about *responses*, not payloads.
6. **`edges` field scope** — only the GD2 route variant carries it (G's episode memory); per-job
   waits keep A's shape without it.

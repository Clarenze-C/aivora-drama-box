# A6a build (GLM): the outbox fan-out, notification intents/attempts, and the sender — the Dramabox Bot delivery chain

Orchestrator: Opus, 19 Nov 2026.
- **Base:** the A4 head, in a fresh worktree the launcher created for you. **HEAD is the A4 head
  the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's
  first content line. (At brief time the A4 head was `ec6b96c` on `feat/a0d-gateway` — the A4
  verify-fix head; if your `git rev-parse HEAD` differs, the launcher's head wins — record it,
  do not "fix" it.)
- **Design note:** for A6a it is written **with the diff** (phase-A spec §10). There is no separate
  critique. You write the note first, in package P0, and the build's one Codex review covers the
  note and the code together.
- **Risk:** at-least-once delivery with an ambiguous-network boundary (Telegram). A-T13's whole
  point is that every crash point resolves to a named, visible state — never a silent duplicate
  or a lost alert. The bot is the operator's only push surface; a dead letter that hides itself
  is a wrong design.
- **Scope: A6a only.** Anything A6a needs from A0–A4 that they lack goes in the report as a
  **finding** — never a change into their code.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:

1. **`phase-A-spec.md`**:
   - §10's A6a row: "Outbox fan-out, intents/attempts/sender";
   - §11's **A-T13** (V3-AT-16; R-11.6): crash before send, after send and before outcome
     persistence; concurrent senders; restart during an ambiguous retry and during backoff; dead
     letter; pre-registration events not sent; no approval path;
   - **§8 in full** — the normative design: §8.1 fan-out through the existing `OutboxDispatcher`
     (each event dispatched once to a **list of registered handlers in the dispatch
     transaction**; the bot handler only inserts a `notification_intents` row, unique per
     `(event_id, channel)`, and records `event_consumptions(consumer='dramabox_bot')`;
     irrelevant event types ignored; **events dispatched before the handler was registered are
     not notified — no backfill**; the handler list is fixed at composition; the handler API
     receives the caller's transaction; every production dispatcher registers the required
     consumers, including A0's `llm_gateway_cancel`); §8.2 the sender's per-attempt protocol
     (insert a uniquely numbered `notification_attempts` row `CLAIMED` and **commit**; call
     `sendMessage` — 10 s timeout, **outside any transaction**; persist the outcome); §8.3 the
     outcome table (`DELIVERED` / 429 `NOT_SENT` at `retry_after` / other 4xx
     `FAILED_PERMANENT` + dead letter / 5xx, timeout, malformed, or an unfinished `CLAIMED`
     found at recovery → `AMBIGUOUS`; **one** retry after an ambiguous attempt, flagged
     `possible_duplicate`, durable and counted globally per intent; then the intent stops
     visibly (`DEAD_LETTER`, shown on Home); backoff timestamps persisted; the sender never
     sleeps inside a transaction); §8.4 the event names, each registered with a payload schema
     (`gate.waiting`, `picks.waiting`, `review.ready`, `release.published`/`failed`/`partial`,
     `track.wait_started`, `track.blocked`, `budget.threshold_reached` — integer
     `threshold_pct`, scope, revision, deduped per crossing — `buffer.low`, `slo.below`,
     `summary.daily`); §8.5 messages (deep link with a configurable base URL, **no approval
     actions**; token and chat ID from FILE credentials; fake transport default, live send
     needs the public-effect switch);
   - §4 (runtime and queues: phase A adds **no new queue lanes** — the sender is its own
     process, not a queue lane; the per-queue worker set is untouched);
   - §6 (lock order — your note's audit row);
   - §13's trace: AC-17 → §8.1, AC-18 → §8.2–8.3, AC-19 → §8.4.
2. **`SPEC-v3.md`**: §3.3 (the Dramabox Bot: a durable outbox — one event per source event,
   deduplicated creation; bounded attempts, each with a timeout; an ambiguous send retried at
   most once and flagged possibly duplicated; a dead letter after the limit; provider message
   IDs recorded; deep links only, no approvals; the bot event list); §15.1's V3-AT-16 row
   (sends exactly once deduplicated; every send has a timeout; no approval path via Telegram);
   §12.5 (restore resumes the outbox without duplicate effects — your restart-safety is what
   makes that true); §19.1 N2 (FILE credentials; the token rotates before go-live).
3. **`REQUIREMENTS.md` R-11.6** and the notifications paragraph (a **dedicated Dramabox Bot on
   Telegram, separate from JARVIS** — never route sends through JARVIS).
4. **`DECISIONS.md`** — the Dramabox Bot rulings (11 Nov): token for @AIVORA_DramaBox_Bot at
   `/root/.secrets/drama-box/dramabox-bot.token` (0600), chat ID at
   `/root/AIVORA/drama-box/dramabox-bot.chat_id` (0600); a test message was delivered 11 Nov
   (message_id 5); **the token was pasted in chat once, so it must be rotated with BotFather
   `/revoke` before go-live — rotation is operator-authorised, never a build step**; Q7
   (dedicated bot, not JARVIS).
5. **G's registrations (OG-5/OG-6 — binding on A6a):** `phase-G-spec.md`'s GD2 row —
   `track.wait_started` admits a **scope-level, jobless payload variant**: `scope:
   'route:dramabox-llm'` (no season, no track), cause `QUOTA_UNREADABLE` | `PACE_WEEK`,
   `retry_at`, `edges: rising`, exactly one event per route pause episode — **no new event
   name; the payload variant is registered in A6a's registry** (per-job waits keep A's per-job
   shape); GD3's two ops edge events `ops.llm_route_paused` / `ops.llm_route_resumed`, payload
   `{route, cause?, retry_at?, probe:{readable, read_at, week_bp_per_day_left?, error?}}`,
   registered with schemas in A6a's registry — **ops edge records, not bot events** (the bot
   handler ignores them; `ops.llm_route_resumed` is never a notification). See the Cross-phase
   requests in `phase-g-v05-REPORT.md` (item 2) and the OG-5/OG-6 rows in its findings table.
6. **A6b's contract (OQ-5, N6R2-4 — supply it, do not leave it open):**
   `A6b-design-note.md` §4's binding — A6a's registry must carry, for each of `summary.daily`,
   `buffer.low`, `slo.below`, the accepted **schema identifier/version plus complete field
   types**: the unavailable-metric representation, reporting scope and claimed summary date,
   execution timestamps, aggregate/correlation identity, and deep-link inputs — **integer
   representations stay mandatory (N6-5)**. Your P1 defines these and the report records the
   accepted identifiers so the orchestrator can pin them into the A6b note (A6b builds in
   parallel; its emitters arrive with A6b's rebase).
7. **`A4-design-note.md` + `a4-build-REPORT.md`**: what A6a consumes — `contracts/v3.py` (the
   A1–A4 payload models and the `VersionedPayload`/`ContractModel` conventions your schemas
   follow), the shared-pin maintenance pattern (the `len(CORE_PAYLOADS)` literal in
   `test_generated_contracts.py` — 62 after A4; the migration version-head lists in
   `test_migrations.py`, `test_t045_finality_migration.py`, `test_season_owner_migration.py`),
   and A4's precedent that the note's §7 lock audit proposes LOCK-ORDER rows in the report
   (LOCK-ORDER.md itself is never edited by the builder).
8. Supporting, same directory: `A1-design-note.md` §2 (the guarded-DDL pattern:
   `md_immutable_columns` / `md_forbid_mutation` / `md_forbid_non_integer_numbers` per table,
   and the catalog tests that pick new tables up automatically), `LOCK-ORDER.md` (§2 ranks;
   **§4's L2 leaf family — "outbox advisory → `domain_events` rows; A6a adds intent / attempt
   inserts only"**; §7 the tracer), and the code surface at your HEAD: `core/events.py`
   (`OutboxDispatcher.dispatch_pending` — one publish callable today, transport is only a
   label; `consume_once`; `event_dispatches` / `event_consumptions`),
   `llm/cancel_outbox.py` (`route_llm_cancel` — A0's consumer as a publish wrapper; the
   fan-out subsumes this shape), `api/compose.py` / `api/worker.py` (composition and the
   process-entry precedents), `contracts/events.py` (`DomainEvent`, the dotted event-type
   pattern), `contracts/registry.py` (`CORE_PAYLOADS` / `SUPPORTING_PAYLOADS`).

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase A.

## What A6a is (and is not)

- A6a is the **delivery chain**: the fan-out (a registered handler list called inside the
  dispatch transaction, each handler receiving the caller's transaction), the bot handler
  (intents + `event_consumptions`), the **event registry** (every §8.4 name with a payload
  schema, plus G's GD2 variant and GD3 ops edge events, plus the A6b trio's complete field
  types), the `notification_intents` / `notification_attempts` tables (migration 0040+), the
  **sender process** (claim → send → outcome → retry/backoff → dead letter → recovery), and
  message rendering (deep links, no approval actions, FILE credentials, fake transport
  default).
- A6a is **not** the emitters: B–G emit their own events through `append_event`, and A6b emits
  the summary trio — A6a only registers schemas and delivers. In phase A no §8.4 emitter exists
  yet, so your tests **synthesise events through `append_event`** (the A4-head emitters
  `llm.cancel_requested`, `amendment.applied`, `track.cancelled`/`rewound` are not bot events —
  the handler ignores them).
- **Send-only.** No Telegram ingress: no webhook, no `getUpdates`, no bot command handling — a
  reply to the bot does nothing because nothing listens. The no-approval-path proof includes
  this absence.
- **Not the production composition** (§9.2's `--composition production` wiring for serve /
  worker / scheduler / sender is A6c); not the scheduler (A6b); not Home or any screen (A5 —
  see P4's dead-letter finding); not V1: the single-publish `OutboxDispatcher` semantics stay
  byte-compatible and `tests/unit/core/test_core_outbox.py` stays green unedited.
- **No new job specs and no new queue lanes.** The sender is a process like the scheduler. If
  the note proves a job type unavoidable, that is a deviation recorded in the report (and a
  `test_job_specs` pin edit listed under Shared-registry edits).

## Packages (commit each one; never amend)

- **P0: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/A6a-design-note.md`**
  (≤ 400 lines), written before any code. It lives in the **main checkout** beside the other
  notes, like the report. **Do not commit it there.** The orchestrator commits docs in the main
  checkout. Your commits are code, in the worktree only. The note contains:
  - **The fan-out API:** how `OutboxDispatcher` grows the registered handler list (in the
    dispatch transaction, handler receives the caller's `tx`), staying byte-compatible with
    the single-publish construction; how a composition freezes the list (fixed at composition;
    post-composition registration raises); how the required-consumers rule is expressed
    (production must register `llm_gateway_cancel`; the composed test app registers the bot
    handler). Decide and record the **partial-failure semantics**: the existing dispatcher
    commits earlier progress and leaves the failing event pending — with N handlers, handler 1's
    intent insert may commit while handler 2 raises; idempotence comes from `consume_once` and
    the `(event_id, channel)` unique constraint. State this explicitly (it is A-T13's
    "pre-registration/crash" reasoning).
  - **The event registry:** every §8.4 name with its payload model (valid + invalid examples,
    the `contracts/v3.py` conventions), the GD2 scope-level `track.wait_started` variant, the
    GD3 ops edge events, the A6b trio's complete field types (integer-only, N6-5), and the
    rule that **dedup-per-crossing and one-event-per-episode are the emitter's duty** (unique
    event identity) — the chain delivers each event exactly once per channel.
  - **The DDL (migration 0040):** `notification_intents` (unique `(event_id, channel)`; state;
    retry/backoff timestamps; the dead-letter marker) and `notification_attempts` (unique
    per-intent numbering; `CLAIMED` → outcome; `possible_duplicate` flag; provider message ID;
    sent-at/outcome-at), guarded per A1 §2 (`md_forbid_mutation`, `md_forbid_non_integer_numbers`,
    append-only where the spec's audit trail demands it), integer-only numbers.
  - **The claim protocol:** how a sender atomically claims a due intent (concurrent senders
    never double-send; SKIP LOCKED / compare-and-set — decide), the per-attempt transaction
    boundary (claim row committed **before** `sendMessage`; outcome persisted after; the 10 s
    timeout outside any transaction), and the **recovery pass** (an unfinished `CLAIMED` found
    at recovery → `AMBIGUOUS`).
  - **Retry, backoff, dead letter:** the outcome state machine exactly as §8.3's table; the one
    ambiguous retry (`possible_duplicate`, durable, counted globally per intent); persisted
    backoff (429 `retry_after` honoured); `DEAD_LETTER` after the limit; **the sender never
    sleeps inside a transaction** (the wait is process-side, reading persisted timestamps).
  - **The sender process:** its entry point and tick loop (recovery → claim → send → persist),
    the offline composition default (fake transport), and how A6c will later select it with
    `--composition production`.
  - **Messages:** the per-event message shapes, the configurable deep-link base URL, and the
    **no-approval-actions** rule (links only); credentials from the two FILE paths; nothing
    logged.
  - **V1 unchanged** list; **§ Lock order** (LOCK-ORDER v1.3: the fan-out transaction stays the
    L2 leaf family — "intent / attempt inserts only"; audit every A6a transaction and say so
    lock by lock; any new rank/row is a **v1.4 proposal in the report**, never an edit to
    LOCK-ORDER.md); **test plan** mapped test → A-T13 clause; **open questions** (do not block:
    take the conservative reading, record it).
- **P1: the event registry + payload schemas.** `contracts/v3.py` grows the notification
  payload models and the registry of §8.4 names (plus GD2's variant, GD3's two ops edge
  events, and the A6b trio with complete integer-only field types). Tests:
  `tests/unit/contracts/test_v3_notification_events.py` — every registered name resolves to a
  schema; valid/invalid examples; GD2's scope variant accepted beside the per-job shape (a
  season-less payload passes, a wrong-scope mashup is refused); the ops edge payload's optional
  fields; the trio's unavailable-metric representation and deep-link inputs. The
  `test_generated_contracts.py` payload-count literal is bumped (a Shared-registry edit — list
  it). (Feeds A-T13's "exactly once per registered event"; unblocks A6b's OQ-5 — record the
  accepted schema identifiers/versions in the report.)
- **P2: migration 0040 + the fan-out dispatcher + the bot handler.** The guarded DDL; the
  A-T16 upgrade maintenance (version-head lists — Shared-registry edits). The dispatcher's
  handler list called in the dispatch transaction with the caller's `tx`; the list frozen at
  composition; the bot handler inserts `notification_intents` unique per `(event_id, channel)`
  + `event_consumptions(consumer='dramabox_bot')`; irrelevant event types ignored;
  **pre-registration events not sent** (an event dispatched before the handler was registered
  never gains an intent — no backfill); the production required-consumers rule expressed for
  the composed app (A0's `llm_gateway_cancel` among them). Tests:
  `tests/integration/v3/test_outbox_fanout.py` — fan-out to N handlers in one dispatch
  transaction (a raise in handler 2 leaves the event pending and handler 1's effect
  idempotent); the bot handler's dedupe on re-dispatch; no-backfill; the freeze; V1's
  `test_core_outbox.py` green unedited. (A-T13: pre-registration events not sent; the dedup
  half of "exactly once".)
- **P3: the sender — claim, send, outcome.** The claim protocol; the per-attempt COMMIT →
  `sendMessage` (10 s timeout, outside any transaction, fake transport) → outcome persistence;
  the §8.3 outcome table; provider message IDs recorded. Tests:
  `tests/integration/v3/test_notification_sender.py` — `ok:true` → `DELIVERED` with the
  message ID; 429 + `retry_after` → `NOT_SENT` and a persisted retry timestamp; other 4xx →
  `FAILED_PERMANENT` + dead letter; 5xx / timeout / malformed → `AMBIGUOUS`; **concurrent
  senders** (two processes, one intent — exactly one send); **crash before send** (a `CLAIMED`
  row committed, the process killed before the call). (A-T13: concurrent senders; crash before
  send; the outcome table.)
- **P4: recovery, the ambiguous retry, backoff, dead letter.** The recovery pass (unfinished
  `CLAIMED` → `AMBIGUOUS`); the one `possible_duplicate` retry, durable and counted globally
  per intent; then `DEAD_LETTER` — **visible**: A6a exposes the dead-letter read (the query /
  helper A5's Home and recovery screens will list); backoff timestamps persisted and honoured
  across restart. Tests: `tests/integration/v3/test_notification_recovery.py` — **crash after
  send and before outcome persistence** (the fake transport delivered; no outcome row; the
  retry is flagged `possible_duplicate`, the first provider message ID retained); **restart
  during an ambiguous retry** (no second retry — the global count holds); **restart during
  backoff** (nothing sent before `retry_at`; no sleep inside a transaction — assert no
  connection holds a transaction across the wait); dead letter after the limit, listed by the
  read. File the A5 interface (Home shows dead letters) as a **finding** — A5 builds in
  parallel; do not build UI. (A-T13: the two crash/restart clauses; restart during backoff;
  dead letter.)
- **P5: messages, deep links, credentials, the live switch.** Per-event message rendering over
  the P1 schemas: a deep link on the configurable base URL; **no approval actions anywhere**;
  the token and chat ID read from the two FILE paths (never env, never logged, never
  committed); the fake transport is the default and **a live send requires the public-effect
  switch** (OFFLINE_MOCK refuses it — prove the refusal, A0D's Settings-validator precedent).
  Tests: `tests/integration/v3/test_notification_messages.py` — every registered **bot** event
  renders a message with exactly one deep link and zero approval affordances; the ops edge
  events render nothing (not bot events); a missing credentials file is a named startup
  error, not a traceback; the live-send refusal offline. (A-T13: no approval path; §8.5.)
- **P6: A-T13 in full, end to end.** `tests/integration/v3/test_a6a_at13.py` — one named test
  per A-T13 clause, through the real composed app (real dispatcher, real sender loop, fake
  transport, crash injection at each boundary): crash before send; crash after send before
  outcome persistence; concurrent senders; restart during an ambiguous retry; restart during
  backoff; dead letter; pre-registration events not sent; no approval path (including: no
  ingress exists — a reply to the bot reaches nothing). Plus the V1-unchanged sweep of the
  outbox/queue suites.

**Not in A6a:** emitting sites for B–G events; the summary trio's emission (A6b); the
scheduler (A6b); the production composition and qualifications (A6c); Home/recovery/costs
screens (A5); any Telegram ingress; any change to V1 behaviour; any change to A0–A4 code (a
gap there is a finding in the report, not a patch); token rotation (operator-authorised).

## Migrations

A6a owns **0040–0049 only** (A5 owns 0037–0039, A6b 0050–0059; the runner applies them in
sorted order, so gaps are fine). Expected: one migration, `0040_v3_notifications.sql`
(`notification_intents`, `notification_attempts`). The head at the A4 base is
`0036_v3_amendments.sql` — re-audit the migration tail at your HEAD
(`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`) and record it in the
note and the report. 0001–0036 bytes are never touched; A5/A6b's future numbers are never
taken.

## Parallel siblings

A5 (UI shell, `feat/a5-ui`) and A6b (scheduler, `feat/a6b-scheduler`) build **at the same
time as you**, each in its own worktree from the same A4 head. **Do not build their parts**,
and expect them not to build yours. Where A6a adds rows to shared registries or shared pins,
list **each such edit in the report under "Shared-registry edits"** (file paths + what
changed), for the later rebase. Expected for A6a: the `len(CORE_PAYLOADS)` literal in
`test_generated_contracts.py`; the migration version-head lists (`test_migrations.py` — 4
assertion sites + 3 list literals, `test_t045_finality_migration.py`, 
`test_season_owner_migration.py`); any handler-registry / composition registration rows.
`test_job_specs`: A6a expects **no** edit (no new job types) — if the note proves one
unavoidable, it is a deviation and lands in the same list.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a6a-outbox`, branch `feat/a6a-outbox`, created by
the launcher from the A4 head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **Resume:** write `a6a-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/`
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6a-build-REPORT.md`); you do not
  commit it, and you do not commit `A6a-design-note.md` either.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on
  a scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests (the new tests plus the test files of the code you
  touched). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (`tests/unit/<dir>` per directory —
  in A4's chain the whole directory took ~61 min under load; the split keeps each command under
  10 minutes; if one directory still exceeds it, split by file and record that), then
  `tests/integration/v3`, then `tests/contract`, then `make lint`. Each command under
  10 minutes. Do not run the full `make check` or `make pilot`; the orchestrator runs the gate.
- Real PostgreSQL. The offline env vars
  (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`),
  `env PATH="/usr/sbin:$PATH"`, `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/a6a-basetemp`. No interactive pytest flags. `make lint` before
  every commit.
- The tracer stays in enforce mode. A6a's transactions stay inside the L2 leaf family (intent /
  attempt inserts only); a blanket tracer registry entry is a defect — any waiver is a v1.4
  proposal in the report.
- **Offline only. No live Telegram traffic in the build** — the fake transport is the default;
  a live send needs the public-effect switch and stays a documented validation task, never a
  build step. No pushes, merges, service restarts or deletions (`rm`). **Never print
  environment variables, keys, tokens or the chat ID**; credentials are read from the FILE
  paths at runtime only. No DNS, TLS or domain activation. The token's rotation is the
  operator's, not yours.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6a-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- the A-T13 clause → test mapping;
- the registry inventory as built: every registered event name → schema identifier/version,
  including the GD2 variant, the GD3 ops edge events, and **the A6b trio's accepted contract
  (OQ-5)**;
- **Shared-registry edits** — every shared row/pin A6a touched, file by file, for the rebase;
- the V1-unchanged proofs (`test_core_outbox.py` and the V1 suites untouched);
- deviations;
- **findings** (anything A6a needs from A0–A4 or A5 that they lack — including the Home
  dead-letter surface);
- pending-ruling items;
- "Resume here".

Top marker when done: `A6a: ALL PACKAGES DONE`. Final message: one line per package (commit
and what it proved), then the final test counts.

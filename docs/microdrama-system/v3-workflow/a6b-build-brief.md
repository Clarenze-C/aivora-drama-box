# A6b build (GLM): the V3 scheduler — try-lock singleton, durable periods + effect intents, calendar triggers, catch-up

Orchestrator: Opus, 19 Nov 2026.
- **Base:** the A4 head, in a fresh worktree the launcher created for you. **HEAD is the A4 head
  the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's
  first content line. (At brief time the A4 head was `ec6b96c`, the A4 verify-fix commit; if your
  `git rev-parse HEAD` differs, the launcher's head wins — record it, do not "fix" it.)
- **Design note: already written, critiqued twice and ruled** — `A6b-design-note.md` v1.2 with
  `a6b-critique-rulings.md` (N6-1..11, all ACCEPTED) and `a6b-recritique-rulings.md` (N6R2-1..5,
  all ACCEPTED, replacement wording binding). **Build from the note as written; you write no
  note.** If anything in it proves impossible against the code, stop at a red test and record a
  finding — never redesign phase A, never weaken an acceptance test.
- **Line anchors:** the note's `service.py`/`janitor.py` line references were verified at
  `7427100`; A1–A4 moved both files (`scheduling/service.py` ~62 lines, `rendering/janitor.py`
  ~90). Re-anchor every cited line at **your** HEAD before editing (grep the symbol, not the
  number) and record real drift in the report's deviations.
- **Risk:** the scheduler is the process that fires money-adjacent work unattended. A-T14 is the
  acceptance: concurrent ticks, lost ownership, recoverable sweeps, no-op crash replay, the 09:00
  Bangkok calendar, catch-up without a backlog storm.
- **Scope: A6b only.** A5 (UI shell) and A6a (outbox fan-out, intents/attempts/sender) build at
  the same time on their own branches from the same head. **Do not build their parts.** Anything
  A6b needs that they own goes in the report as a **finding** — never a change into their code.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:

1. **`A6b-design-note.md` v1.2** — the build's authority, with both rulings files beside it.
   Every numbered finding (N6-1..N6-11, N6R2-1..N6R2-5) and both open-question tables (§10,
   OQ-1..OQ-7) are binding. The note's sections are the package plan below: §1–§2 (migration,
   guarded DDL), §3 (the singleton), §4 (periods, effects, intents, append-once), §5 (calendar,
   eligibility, the one-time cutover), §6 (metrics, health), §7 (V1 coexistence), §8 (lock
   audit), §9 (the test plan S1–S7 this brief maps to packages).
2. **`phase-A-spec.md`**: §10's A6b row ("Scheduler: try-lock singleton, calendar triggers,
   periods + effect intents, catch-up"; **critiqued first**, AR-5); §11's **A-T14**; §9.1 (the
   scheduler: singleton, durable periods, calendar triggers, catch-up, definitions); §9.2 items
   1–2 **scheduler-startup only** — A6b keeps `scheduling/__main__.py` building the offline world
   exactly as today; production composition, qualifications and fail-closed exits are **A6c**
   (AC-21); §1 (V1 preserved by enforcement — the guards A6b preserves, never a V1 test
   adapted); §6 (lock order — the ranks the note's §8 audit speaks in); §8.4 (event names — the
   emission boundary with A6a).
3. **`SPEC-v3.md`**: §1 (hard rules: paid effects, gates, offline-first); §2.2 (the two-track
   state model the metrics scope over); §9.4 (throughput SLO: ≥ 1.25 approved episodes/day while
   RELEASING, catch-up ≥ 2/day for 2 days, buffer ≥ 3 days with alerts below 2).
4. **`LOCK-ORDER.md` v1.3** — normative ranks. L16 (scheduler singleton) is already rank 0
   ("session / process / file locks", LO-7). Cite ranks from it; **do not edit it** (below).
5. **`A4-design-note.md` §2 + `a4-build-REPORT.md`** — what A6b consumes: `effective_approval` /
   `approval_is_effective` (readers take no locks; the note's §6 metric queries are that rule's
   SQL expression, and **if the two ever drift, A4's reader rules**), `approval_supersessions`
   (0036), and A4's transaction-inventory shape as the model for A6b's report.
6. Supporting, same directory: `A1-design-note.md` §7 (the V1 selector guards A6b preserves —
   the note's §7 table), `phase-A0-spec.md` §5.3 (the two-minute LLM reconciler whose trigger
   A6b adds), `codex-a-critique.md` **AC-20** and `codex-a-recritique.md` **AR-5** (the binding
   wording the note implements; `DECISIONS.md` has no A6b-specific ruling), and the code surface
   at your HEAD: `S/scheduling/service.py` (`fire`, selectors, dispatch paths),
   `S/scheduling/registry.py`, `S/scheduling/__main__.py`, `S/persistence/db.py` (the
   `advisory_lock` precedent at `:228-258`), `S/core/events.py` (`append_event`, `S/llm/reconciler.py`,
   `S/rendering/janitor.py` (`_lease_event`, `_evidence`), `S/workers/janitor.py`,
   `M/0017_schedule_state.sql` (the guard pattern and the retired state table),
   `M/0005_distribution_and_analytics.sql` (`platform_posts` shape), and the tests
   `X/unit/pipeline/test_scheduling_registry.py` (**stays byte-identical**),
   `X/contract/pipeline/test_scheduling_contract.py`, `X/integration/persistence/test_migrations.py`
   + `test_schema_catalog.py`, `X/integration/pipeline/test_scheduler_driven_path.py`,
   `X/conftest.py` (ephemeral-PostgreSQL fixtures).

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase A.

## What A6b is (and is not)

- A6b changes scheduler **behaviour only**: the singleton tick, durable firing periods and effect
  intents, calendar triggers, catch-up, the one-time `schedule_state` cutover, the two-minute
  `llm-reconciler` trigger, and the metric definitions with their health query. It changes
  **when** triggers fire and **how effects are made durable and recoverable** — never **what V1
  selects** and never V1 timing: every V1 job semantic key keeps today's exact bytes
  (`sched:{schedule_id}:{bucket}:…`, N6-3), and **no V1 timing test is adapted anywhere**.
- A6b is **not**: production composition, role dependencies or qualifications (A6c, AC-21); the
  outbox dispatcher, sender, Bot, or any event **payload-schema registration** (A6a); any UI or
  route (A5); phase B+ V3 production selectors (phase A has none — A6b's V3 triggers enqueue
  nothing and start no production work); release slots or teaser scheduling (phase F —
  **catch-up is never permission to publish missed or held slots**); and `schedule_state` is
  retired as the source of truth by the cutover, **not destroyed** — its rows and guards stay as
  untouched history.
- All effects follow the note's §4 command/effect table: the caller's transaction passes
  **through** the atomic handlers; claim first, effects in the same transaction (ATOMIC) or
  intent committed first (INTENTS); every V3 enqueue or adoption path routes through A3's fence;
  the V1 cadence inserts episodes only, no V3 tracks.

## The A6a event contract (OQ-5) — the one open gate

The note (N6R2-4) holds OQ-5 open: `summary.daily` / `buffer.low` / `slo.below` payload schemas
are A6a's, and the accepted schema identifier/version plus complete field types must be pinned
**before the summary-payload code is written**. The orchestrator launched A6a in parallel with
A6b — the ruling that makes that consistent: **OQ-5 gates the `v3-daily-summary` emission
package (P7) only**; everything P1–P6 needs is already pinned in the note (§6 names the integer
fields). Work P7 as follows:

1. Before writing P7 code, read A6a's pin from the **main checkout** (A6a writes its note before
   its code): `A6a-design-note.md` (and `a6a-build-REPORT.md` if further along) — the accepted
   schema identifier/version and complete field types for each of the three events, including the
   unavailable-metric representation.
2. Record the pin **verbatim** in your report under "A6a event contract pin (OQ-5)" — that
   record is what closes OQ-5 for this build; the orchestrator folds it into the note afterwards.
3. On your branch A6a's registrations do not exist: `append_event` validates the generic
   `DomainEvent` contract today, so emission works — your tests must additionally assert the
   pinned field types and integer-only payloads so drift fails in **your** suite. When A6a's
   per-name registrations land at the rebase they must accept the same bytes; list that as a
   rebase row under "Shared-registry edits".
4. **If the pin is still absent when you reach P7:** stop P7 at its red test, record the finding
   and the wait state under "Resume here", and continue with nothing else left dangling — P7 is
   last by design. Never invent schema fields, never proceed on an unpinned schema.
5. Carry OQ-5's final state as a pending-ruling item in the report either way.

## Packages (commit each one; never amend)

A-T14's clauses — (a) concurrent ticks, one runs, the other skips without blocking; (b) lost
ownership stops new actions; (c) a multi-transaction sweep's unfinished effects stay recoverable;
(d) crash replay of a direct action is a no-op; (e) calendar 09:00 Bangkok; (f) catch-up fires
only the latest missed period — map to packages as marked. Test files are the note's §9 S1–S7.

- **P1: migration `0050_v3_scheduler_periods.sql` + catalog.** The note's §1–§2 exactly:
  `scheduler_ticks`, `scheduler_firings`, `scheduler_effect_intents`, all guarded per the
  `M/0017` pattern (immutable identity columns, no DELETE/TRUNCATE, integer-only numbers), the
  partial index on PENDING intents. `EXPECTED_TABLES` + the version-head lists in
  `X/integration/persistence/test_migrations.py` gain their rows (A-T16 pattern; A4's 0036 case
  is the model); the catalog guard tests then cover the three tables automatically. Tests:
  `tests/integration/persistence/test_migrations.py::test_a6b_0050_scheduler_tables_upgrade`
  (applies on the populated phase-A-head database; applied-below checksums unchanged; TRUNCATE
  and integer guards fire; `failure_kind` and `'CUTOVER'` `effect_mode` covered). (Note §9 S6;
  underpins all of A-T14.)
- **P2: the singleton and the tick.** §3: `Database.try_advisory_lock(key1, key2)` on a
  dedicated connection beside the existing `advisory_lock` precedent (unlock in `finally` only if
  acquired, connection closed even if unlock fails); `TickOwnership` (`acquired`, injectable
  `still_held()`; a connection error inside it counts as False); the two-int key
  `(0x6D645F73, 0x63686564)`; the `fire()` rewrite keeping its signature and return type —
  lock-or-skip (a skip writes **nothing**), tick open + orphaned-`RUNNING` close, watermark
  read, fire per mode, close with the explicit success definition (N6-11), `finally` release.
  `still_held()` checked before each independently started action; loss → nothing new starts,
  tick ends `ABORTED_LOST_OWNERSHIP`. `only=` and the `__main__` one-shot stay. Tests:
  `tests/integration/v3/test_scheduler_singleton.py` — S1 (concurrent ticks: exactly one
  `SUCCEEDED`, the other returns well inside the first's hold with no writes; success
  definition; ATOMIC-rollback precondition cases can land here or in P4 as the file grows) and
  the S2 process module (real `SIGKILL` releases the lock; `pg_terminate_backend` of the
  dedicated connection mid-sweep → `still_held()` False → no subsequent action; orphan close).
  **A-T14 (a), (b).**
- **P3: registry v2, periods, eligibility, the cutover.** §5: `CalendarTrigger(local_time, tz)`
  with candidate = latest scheduled instant ≤ injected now and `period_key` = the candidate's
  scheduled local date (midnight leaves the candidate unchanged, 09:00 advances it, N6R2-5);
  `raw_period` vs the unchanged prefixed `period_key`; interval `elapsed` (default) vs `bucket`
  eligibility; the watermark rule (candidates older than it never fire; calendar compares dates,
  interval compares bucket integers); the due rule — at most one firing per trigger per tick,
  at most the latest missed period; first run fires the current latest-due period once; the
  one-time `schedule_state` → `scheduler_firings` cutover under the singleton in the first tick
  (`effect_mode='CUTOVER'`, `fired_at` verbatim, idempotent, no job-key changes); registry gains
  `v3-daily-summary` and `llm-reconciler`; `SCHEDULES_VERSION` "1" → "2".
  `tests/unit/pipeline/test_scheduling_registry.py` stays **byte-identical**. Tests: the registry
  cases of `tests/contract/pipeline/test_scheduling_contract.py` (S7 — `raw_period` vs prefix,
  ICT boundary, bucket math, eligibility split, version "2", the `schedule_state` read at `:32`
  swapped to `scheduler_firings` with **identical assertion values**) and
  `tests/integration/v3/test_scheduler_calendar.py` (S4 minus the summary-emission cases —
  candidate/boundary/midnight/execution-≠-claim/backward-clock/catch-up/collision/cutover).
  **A-T14 (e), (f).**
- **P4: firing claims, ATOMIC effects, intents, the recovery pass, append-once.** §4: the claim
  rule (`INSERT … ON CONFLICT (trigger_id, period_key) DO NOTHING RETURNING`; no row → skip);
  the enqueue schedules' per-enqueue transactions collapse into the one firing transaction; the
  `w03` cadence insert moves into it with A1's refusal guard inside; the intent lifecycle
  (PENDING → COMPLETED / FAILED(RETRYABLE|TERMINAL) / SUPERSEDED only after durable successor
  cover); the **bounded recovery pass** (§3 step 4 — unfinished `PENDING` and
  `FAILED`/`RETRYABLE` obligations resolved independently of eligibility and claims, reusing
  canonical recovery identities without reclaiming the firing); the **transaction-safe
  append-once path** for canonical events (N6R2-1: a matching deterministic `event_id` returns
  the stored event — no second sequence increment, no transaction failure; a conflicting payload
  under the same id fails explicitly; the `_lease_event`-built lease-clean events covered, not
  just `_evidence`). Tests: `tests/integration/v3/test_scheduler_recovery.py` (S3 — recovery
  without the marker, independence of claims, retryable vs terminal, evidence replay with
  unchanged aggregate sequence, crash replay of a direct action → no-op) plus the S1/S2 cases
  that need claims (claim race after release; no double-paid attempt — the original attempt
  identity reused; kill before/after intent commit, same-period and rollover recovery
  re-entering through `fire()`). **A-T14 (c), (d).**
- **P5: the INTENTS sweeps wired.** §4's trigger rows + §7's coexistence: `w05-render-dispatch`
  and `w05-render-poll` (claim + intent first, then the existing multi-transaction flows with
  ownership checked before each lease/pod action and each shot dispatch, recovered dispatch
  reusing the original operation/attempt identity), `w12-workers-janitor`, `w12-gpu-janitor`
  (janitor evidence through the append-once path), the new `llm-reconciler` trigger (120 s
  bucket eligibility) running `LlmReconciler.reconcile_due()` under A0's audited own-worker
  contract with A3's fence on adoption. Every legacy selector's V1 guard preserved; job keys
  byte-identical. Tests: extend `test_scheduler_singleton.py` / `test_scheduler_recovery.py`
  with the sweep integrations, incl. the **real render-dispatch takeover** (terminate A's lock
  backend mid-dispatch, B recovers, one original attempt/provider operation, no later action by
  A — N6R2-5) and the S7 **fence race** (reconciler adoption vs a `content_revision` bump →
  quarantined, never installed). **A-T14 (b), (c) in the real sweeps.**
- **P6: metrics and health.** §6: `S/scheduling/metrics.py` — plain parameterised SQL only
  (injected, aware timestamps; **never SQL `now()`**), filtering `seasons.workflow_version='v3'`;
  the SLO query as A4's `effective_approval` rule in SQL (latest non-superseded `EPISODE_FINAL`
  decision, windowed by that approval's own timestamp; distinct episodes; cancelled episode
  scopes and cancelled season ancestors excluded); the buffer query (distinct future Bangkok
  dates of `FULL_EPISODE` posts bound to the effective approval; stale-bound posts never count;
  promo/hook slots never inflate); activation gating (buffer under `LAUNCH_APPROVED`/`RELEASING`,
  SLO only under `RELEASING`, otherwise unavailable and silent); integer-only rates
  (`4 × approved_count < 5 × window_days`, cross-multiplied — no division, no floats);
  `health(now, interval_s)` — last `SUCCEEDED` tick non-future and within 3 × the interval;
  skips confer nothing. Tests: `tests/integration/v3/test_scheduler_metrics.py` (S5 in full —
  authority/reapproval/supersession, cancellation without production-state change, buffer scope,
  gating, integer guards, health window/future/skip/orphan/errors). (Feeds P7; A-T14 (e)'s
  definitions.)
- **P7: the `v3-daily-summary` trigger — OQ-5-gated, last.** §4's calendar row + §5: claim +
  `append_event` **on the same caller transaction** (one ATOMIC firing transaction: claim →
  `summary.daily`, plus `buffer.low`/`slo.below` only while breaching); at most one of each per
  period; the payload's `date` is the claimed summary date with the reporting window bounded by
  it, never by execution time; payload construction **exactly per the A6a pin recorded in the
  report** (the OQ-5 section above governs this package). Tests: the summary cases of
  `test_scheduler_calendar.py` (once per period; breaching → both alerts exactly once;
  non-breaching → absent) and the S7 atomicity case (rollback → no event, no firing). The S7
  fan-out half (A6a's dispatcher delivering once committed) is **A6a's** — record it as a rebase
  row and finding, do not build it. **A-T14 (e) end to end.**

**Not in A6b:** production compositions and qualifications (A6c); the outbox dispatcher, sender,
Bot, and the three event-name payload-schema registrations (A6a); any UI, route or template
(A5); phase B+ selectors and any V3 production work; slots, teasers, publishing (phase F); any
change to V1 selection, V1 timing assertions or V1 job keys; deleting or rewriting
`schedule_state` history.

## Migrations

**This package owns numbers 0050–0059 only** (A5 owns 0037–0039, A6a 0040–0049; the runner
applies in sorted order, so the gap below 0050 is fine — on your branch the head is 0050 even
though 0037–0049 are absent). Plan for exactly one: `0050_v3_scheduler_periods.sql` (the note's
A6b-1; its numeric filename resolves here, at build time, after re-auditing the tail). Re-audit
at your HEAD (`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`; at the
A4 base it ends `0034, 0035, 0036_v3_amendments.sql`) and record the tail in the report.
**Applied migration bytes are never edited** — 0001–0036 are untouchable. A second migration
(0051+) only if the note forces it, and the report explains why.

## Parallel siblings and shared registries

A5 (`.scratch/a5-ui`, `feat/a5-ui`) and A6a (`.scratch/a6a-outbox`, `feat/a6a-outbox`) build at
the same time on the same head; the later merge order is **A4 → A5 → A6a → A6b**, rebasing each
onto the previous. Therefore:

- **Do not build their parts** (UI, outbox, sender, event registrations) even where A6b touches
  the same files; A6b's diffs in shared files stay minimal and listed.
- **Every edit to a shared registry or shared test file goes in the report under
  "Shared-registry edits"**, file + the exact rows/lines changed. The known ones:
  `EXPECTED_TABLES` and the version-head lists (4 assertion sites + 3 list literals) in
  `tests/integration/persistence/test_migrations.py`; the `schedule_state` → `scheduler_firings`
  state-source swap in `tests/contract/pipeline/test_scheduling_contract.py:32` (assertion
  values identical); any lock-tracer registry rows the new transactions need; the A6a rebase
  rows from the OQ-5 section. `SCHEDULES_VERSION` and the scheduling modules are A6b's alone —
  list them anyway for completeness.
- **LOCK-ORDER v1.4 proposals, not edits:** do **not** edit `LOCK-ORDER.md`. The note's §8 rows
  (#0 the rank-0 two-int singleton on a dedicated connection; #1 tick open/close; #2 due-read;
  #3 ATOMIC firing tx; #4 intent claim tx; #5 sweep transactions unchanged, owned by their
  components; #6 the reconciler's A0-audited transactions; #7 the summary firing tx) go in the
  report verbatim under "LOCK-ORDER v1.4 proposals", citing LOCK-ORDER v1.3 ranks (L16 is
  already rank 0). The tracer stays in enforce mode; if any A6b transaction cannot be expressed
  in the existing ranks, that is a red test + finding, not a registry hack.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a6b-scheduler`, branch `feat/a6b-scheduler`, created
by the launcher from the A4 head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **Resume:** write `a6b-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/`
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6b-build-REPORT.md`); you do not
  commit it, and you do not commit `A6b-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on
  a scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests (the new tests plus the test files of the code you
  touched). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (`tests/unit/<dir>` per directory —
  under load a whole directory ran ~an hour in A4's chain; keep each command under 10 minutes;
  split by file if one directory still exceeds it), then `tests/integration/v3`, then
  `tests/contract`, then `make lint`. Each command under 10 minutes. Do not run the full
  `make check` or `make pilot`; the orchestrator runs the gate.
- **No V1 timing test is adapted** (N6-4): `tests/unit/pipeline/test_scheduling_registry.py`
  stays byte-identical; the contract test's assertion values are untouched.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under
  the network guard). The offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK
  MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
  MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/a6b-basetemp`. No interactive pytest flags. `make lint` before every
  commit. Process-death tests (`SIGKILL` subprocesses) are part of S2 — run them under the same
  CPUQuota scope.
- Offline only. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6b-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- the A-T14 clause → test mapping ((a)–(f), each naming its file and cases);
- **the migration tail re-audit** and the 0050 receipt;
- **Shared-registry edits** (every row, for the A5/A6a/A6b rebase);
- **LOCK-ORDER v1.4 proposals** (the note's §8 rows against v1.3 ranks);
- **A6a event contract pin (OQ-5)** — verbatim, or the recorded absence and stop;
- the drift found re-anchoring the note's line refs;
- deviations; findings (anything A6b needs from A0–A4 or A6a that they lack); pending-ruling
  items; "Resume here".

Top marker when done: `A6b: ALL PACKAGES DONE`. Final message: one line per package (commit and
what it proved), then the final test counts.

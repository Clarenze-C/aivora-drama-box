# A6b build report — the V3 scheduler (try-lock singleton, durable periods, calendar triggers, catch-up)

**Base SHA (git rev-parse HEAD at start): `ec6b96ccc08cbfaae3d21970b733da7d1d81bf7f`** (the A4
verify-fix head, as the launcher recorded).

Builder: GLM-5.3. Brief: `a6b-build-brief.md`. Authority: `A6b-design-note.md` v1.2 with both
rulings files (all findings ACCEPTED, replacement wording binding).

A6b: ALL PACKAGES DONE

## Status

| Package | What | Commit | Status |
|---|---|---|---|
| P1 | migration `0050_v3_scheduler_periods.sql` + catalog rows | `7d6c265` (+fmt `946ea13`) | done |
| P2 | singleton + tick (`try_advisory_lock`, `TickOwnership`, `fire()` rewrite) | `20e087f` | done |
| P3 | registry v2, calendar, eligibility, the cutover | `9ede9cc` | done |
| P4 | firing claims, ATOMIC effects, intents, recovery pass, append-once | `70cccb8` (with P5) | done |
| P5 | INTENTS sweeps wired (w05/w12/llm-reconciler) | `70cccb8` (with P4) | done |
| P6 | metrics + health (`scheduling/metrics.py`) | `3f6a248` (+style `76f41a3`) | done |
| P7 | `v3-daily-summary` emission (the A6a pin, OQ-5 closed) | `d852424` | done |

## Resume here

**Done — awaiting the orchestrator's gate.** Final state at `0105058` (P1–P7 at `d852424`,
plus the sweep-round fix): the A6b suites green
(`test_scheduler_singleton` 11, `test_scheduler_recovery` 16 — the kill test parametrized ×3 —
`test_scheduler_calendar` 15, `test_scheduler_metrics` 13, the scheduling contract 14 incl.
the S7 registry cases, `test_migrations`+`test_schema_catalog` 21; 69 scheduler-contract node
ids in total), plus `tests/unit/llm`+`tests/unit/workers` 169, `tests/unit/rendering`+workers
528, and the driven-path 2/2 twice. The final split sweep (unit by directory,
`tests/integration/v3`, `tests/contract`, `make lint`) ran after the P7 commit — results
under "Final sweep" below. `make check` / `make pilot` remain the orchestrator's.

## Migration tail re-audit (at build start)

`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`:

```
microdrama/migrations/0034_v3_cap_amendments.sql
microdrama/migrations/0035_v3_fence_quarantine.sql
microdrama/migrations/0036_v3_amendments.sql
```

Tail ends at 0036 as the brief expected → **0050 is A6b's number, exactly one migration, no
second.** 0037–0049 are absent on this branch (A5/A6a own them); the runner sorts, so the gap
is fine — the on-branch head is 0050.

**0050 receipt:** `0050_v3_scheduler_periods.sql` = the note's §2 DDL verbatim
(`scheduler_ticks`, `scheduler_firings`, `scheduler_effect_intents`, the partial PENDING
index, all four guard families per table). Verified by
`test_migrations.py::test_a6b_0050_scheduler_tables_upgrade` (applies on the populated 0036
head; rows survive compared; applied checksums unchanged; TRUNCATE/DELETE/identity-immutable/
integer-number guards fire on all three tables; CHECK vocabularies incl. `'CUTOVER'` and
RETRYABLE/TERMINAL; both raw-token shapes; the unique claim identities; the PENDING index).

## Red / green lines (exact node ids)

### P1

- RED `tests/integration/persistence/test_migrations.py::test_a6b_0050_scheduler_tables_upgrade`
  → `AssertionError: Right contains one more item: '0050'`; scratch branch `wip/a6b-p1-red`
  (`d4d2a8f`), restored onto the build branch.
- Construction reds (test-side, fixed in-package): every firing INSERT must name `effect_mode`
  (the note's DDL correctly has no default); probe period keys must be integers (`m-ATOMIC`
  fails the token CHECK); `2026-13-40`/`20261118` are LEGAL tokens (the CHECK is shape-only;
  the Python writer derives real dates) — the bad-key probe list now uses genuine shape
  violations; `UPDATE … fired_at = now()` inside one implicit transaction is a frozen-clock
  no-op → `+ interval '1 hour'`.
- GREEN: `test_migrations.py` + `test_schema_catalog.py` **21/21** (52.8 s).

### P2

- RED `tests/integration/v3/test_scheduler_singleton.py` (collection) →
  `ImportError: cannot import name 'SCHEDULER_LOCK_KEY'`; scratch branch `wip/a6b-p2-red`
  (`cf3802d`).
- GREEN: the S1/S2 suite **10/10**; the scheduling contract 12/12; the unit registry file
  (byte-identical) green; `tests/integration/pipeline/test_scheduler_driven_path.py` **2/2**
  (293 s) — V1 progression through the rewritten `fire()` end to end.

### P3

- RED `tests/contract/pipeline/test_scheduling_contract.py` + `test_scheduler_calendar.py` →
  16 failed (no registry v2 / no claims / no cutover); scratch branch `wip/a6b-p3-red`
  (`73e199b`).
- Construction reds fixed in-package: `season_scope` lives in `contracts.examples`; the
  first-fire catch-up date (Nov 15 10:00 BKT claims Nov 15, not Nov 16); the pinned W12 test
  forced the llm-reconciler relabel (see Deviations); the eligibility-split contract case
  initially ignored that bucket/calendar schedules are always handed to the caller.
- GREEN: calendar 10/10, contract 18/18 (after P3), unit registry 4/4, singleton 10/10;
  driven-path re-run after P3 **2/2** (270 s, background).

### P4+P5 (one commit — see Deviations)

- RED `tests/integration/v3/test_scheduler_recovery.py` against the P3 head via a temp
  worktree → `ImportError: cannot import name 'append_event_once'`; scratch branch
  `wip/a6b-p4-red` (`245c7a8`).
- Construction reds fixed in-package: the scripts FK for the manifest seed; the
  budget-account/category scaffold for V1; a reference asset + `required_reference_asset_ids`
  for the render gate; `budget account is missing category rows` → allocations; the
  fresh-watermark instant in the independence test; Shot enum values.
- GREEN: recovery 16/16 (after P5's additions), singleton (incl. the takeover) 12/12,
  calendar 15/15, contract 18/18, `tests/unit/llm` + `tests/unit/workers` **169/169**
  (guard parameters), `tests/unit/rendering` + workers **528/528** (12:37 — the
  `_lease_event`/`_evidence` append-once change against the existing janitor suites).

### P6

- RED `tests/integration/v3/test_scheduler_metrics.py` against the P5 head via a temp
  worktree (`wip/a6b-p6-red`, `2da38ef`) → no `microdrama.scheduling.metrics`.
- Construction reds fixed in-package (seeding against the real guard matrix): READY packages
  with aligned caption tracks per approval, per-episode package/caption versions, the V3
  decision identity (gate activation + DECIDED event) for every approval, per-revision
  approvals, `release_scope_hash`, asset `media` for VIDEO, `dedupe_key` shape, the
  asset-sha FK — and the two structural ones: **`approval_events.created_at` is server
  clock-forced (0007)**, so the SLO window tests claim a Bangkok date two days ahead and the
  "outside the window" arm uses a window that closed a second ago.
- GREEN: metrics **13/13**.

### P7

- RED the summary-emission cases in `test_scheduler_calendar.py` against the P6 head via a
  temp worktree (`wip/a6b-p7-red`, `8a9f711`) → the interim claim-only handler emits nothing.
- Construction reds fixed in-package: UUIDs compare in canonical string form; the breaching
  scope needs an actual (empty-but-releasing) season — an empty scope emits nothing by the
  recorded interpretation; the healthy arm must claim a date ~2 real days ahead so the
  clock-stamped approvals fall inside its SLO window, with posts ahead of that claim's local
  today.
- GREEN: calendar **15/15**; the whole scheduler surface **54/54** in one pass (111 s).

## A-T14 clause → test mapping

| Clause | File(s) and cases |
|---|---|
| (a) concurrent ticks, one runs, the other skips without blocking | `test_scheduler_singleton.py::test_concurrent_ticks_exactly_one_runs_the_other_skips_without_writing`; `test_skip_confers_no_tick_row_and_no_state`; `test_real_process_death_releases_the_lock` |
| (b) lost ownership stops new actions | `test_scheduler_singleton.py::test_lost_ownership_stops_subsequent_triggers` (backend death, scheduler alive), `test_backend_death_flips_still_held_false`; `test_scheduler_recovery.py::test_lost_ownership_mid_janitor_sweep_stops_items` (mid-sweep, intent stays PENDING); `test_scheduler_singleton.py::test_real_render_dispatch_takeover_one_original_attempt` (A alive mid-dispatch, no later action by A) |
| (c) a multi-transaction sweep's unfinished effects stay recoverable | `test_scheduler_recovery.py::test_unfinished_effect_recovered_without_the_marker`, `test_recovery_independent_of_period_claims_and_eligibility`, `test_supersede_only_after_durable_successor_cover`, `test_kill_around_the_canonical_effects_recovers_through_fire[before-intent/after-intent/after-effect]` (real SIGKILL, same-period + rollover, re-entered through `fire()`), `test_real_render_dispatch_takeover_one_original_attempt` (B recovers during A's in-flight dispatch) |
| (d) crash replay of a direct action is a no-op | `test_scheduler_recovery.py::test_crash_replay_of_render_dispatch_is_a_noop` (one lease semantic key, one provider operation, attempts never re-minted), `test_lease_clean_event_replays_through_append_once` + `test_append_once_replay_returns_stored_event_sequence_unchanged` + `test_janitor_evidence_once_arm_dedupes` (canonical events exactly once, sequence unchanged, conflicting reuse refused) |
| (e) calendar 09:00 Bangkok | `test_scheduler_calendar.py::test_catchup_at_wed_0800_claims_tuesday_and_advances_at_nine`, `test_midnight_leaves_the_candidate_unchanged_nine_advances`, `test_backward_clock_never_resurrects_a_period`, `test_bucket_eligibility_claims_each_120s_bucket_once`; the definitions in `test_scheduler_metrics.py`; the emission end to end: `test_summary_emitted_once_per_period_with_the_pinned_fields`, `test_breaching_fires_both_alerts_once_nonbreaching_fires_none`, `test_gated_scope_reports_unavailable_and_alerts_nothing`, `test_emission_is_atomic_with_the_claim` |
| (f) catch-up fires only the latest missed period | `test_scheduler_calendar.py::test_catchup_after_downtime_fires_only_the_latest_missed_period` (Mon claimed, Wed 10:00 claims Wed, Tue never replays), `test_interval_multi_bucket_jump_claims_once_and_first_run_claims_once`, `test_claimed_period_is_never_refired_unique_key_backstop`; the cutover tests prove no replay at the upgrade |

Plus S7's fence race: `test_scheduler_recovery.py::test_reconciler_fence_race_quarantines_never_installs`
(the scheduler-driven reconciler adopts through A3's fence — quarantined evidence, the op
recorded, the stale result NOT installed, no continuation).

## Shared-registry edits (for the A5/A6a/A6b rebase; merge order A4 → A5 → A6a → A6b)

| File | Rows changed |
|---|---|
| `tests/integration/persistence/test_migrations.py` | `EXPECTED_TABLES` += `scheduler_ticks`, `scheduler_firings`, `scheduler_effect_intents`; the version-head lists at (current lines) 200/288/364 gain `"0050"`, and the assertions at 508/669/852/1052/1229/1488 gain `"0050"` — **9 sites, not the brief's 7** (A5's 0037–0039 and A6a's 0040–0049 will extend the same lists; the dynamic `[m.version for m in discover()]` sites need nothing) |
| `tests/contract/pipeline/test_scheduling_contract.py` | the `:32` state-source read swaps `SELECT schedule_id FROM schedule_state` → `SELECT DISTINCT trigger_id FROM scheduler_firings`, assertion values identical; + 5 new registry-v2 test functions (S7 pure cases); + the collision case |
| `tests/lock_tracer.py` | **no rows needed** — no A6b transaction takes an explicit ranked row lock; the singleton is rank 0 on a dedicated connection the pool tracer never sees |
| `S/scheduling/registry.py`, `S/scheduling/service.py`, `S/scheduling/metrics.py`, `S/scheduling/__init__.py`, `S/persistence/db.py`, `S/persistence/__init__.py`, `S/core/events.py`, `S/rendering/janitor.py`, `S/workers/janitor.py`, `S/llm/reconciler.py`, `S/pipeline/world.py` | A6b's own modules (listed for completeness): registry v2 + `SCHEDULES_VERSION "2"`; the `fire()` rewrite + claims/intents/recovery/summary; metrics; `TickOwnership` + `Database.try_advisory_lock`; `append_event_once`; the janitor deterministic-id arms + `sweep(guard=)`; `reconcile_due(guard=)`; the world's `llm_reconciler` |
| `tests/integration/v3/test_scheduler_{singleton,calendar,recovery,metrics}.py` | new A6b test files |
| **A6a rebase rows (OQ-5)** | A6a's per-name payload registrations (`SummaryDailyPayload`/`BufferLowPayload`/`SloBelowPayload` → `summary.daily`/`buffer.low`/`slo.below`) must accept the bytes A6b emits — my tests assert the pinned field types and integer-only payloads (`test_summary_emitted_once_per_period_with_the_pinned_fields`), so drift fails in A6b's suite at the rebase; A6a's dispatcher-delivers-once fan-out half of S7 is **A6a's** (A6b emits only; the brief's rebase row) |
| `S/rendering/janitor.py` once-arms | shared with nobody (A5 UI, A6a outbox touch other files); `_evidence(once=True)` at `janitor.ownership_closed`, `janitor.late_pod_adopted`, `janitor.terminal_pod_terminate_verified`, `janitor.orphan_pod_stopped`, `janitor.terminal_pod_terminate_verified_by_absence`, `janitor.reservation_released`; `action_failed`/`billing_ingested` keep generated ids (recurring observations) |

## LOCK-ORDER v1.4 proposals (the note's §8 rows against v1.3 ranks; LOCK-ORDER.md untouched)

| # | Transaction (note §8) | Locks, in order | v1.3 rank citation |
|---|---|---|---|
| 0 | Singleton advisory lock | session-level `pg_try_advisory_lock(0x6D645F73, 0x63686564)` two-int form, dedicated connection, outermost, never inside a row-lock transaction | rank 0 (L16 already rank 0, LO-7) |
| 1 | Tick open / orphan close / tick close | `scheduler_ticks` insert + orphan update, single-table; no §2-rank lock | conforms (no ranked locks) |
| 2 | Due-read | read-only `scheduler_firings` watermark scan + eligibility math | conforms (no locks) |
| 3 | ATOMIC firing tx | firing claim (unique `(trigger_id, period_key)`, raw token) FIRST, then job INSERTs / the w03 episode INSERT (V1 rows only, A1's refusal guard inside) / `append_event` on the caller tx (`aggregate_sequences` → `domain_events`) | rank 5 inserts only (LO-8 implicit); no track/domain/lease/budget lock — the scheduler only proposes work |
| 4 | INTENT claim tx | firing claim → PENDING intent INSERT → (deferred) supersede UPDATE, same table, `scheduler_effect_intents_pending` index | conforms (no ranked locks) |
| 5 | Sweep transactions (janitors, render dispatch/poll) | unchanged, owned by their components; A6b adds only the §3 ownership guard between their transactions | A1 §9's audits stand |
| 6 | `llm_reconcile` sweep | A0's audited RESUME/adoption transactions; A3's fence order (track SHARE, `expected_content_revision`) before job locks | rank 6a/6c + A3 §7; A0/A3's audits cover it |
| 7 | Summary firing tx | firing claim → `append_event` caller tx (`aggregate_sequences` → `domain_events`); delivery exclusively downstream (A6a dispatcher → sender), never inline | leaf-family shape as today's emitters; conforms |

Competing-transaction note (§8's paragraph verified in code): two schedulers serialise on #0;
after a crash the lock is gone and any claim race settles on #3/#4's `ON CONFLICT DO NOTHING`
(the loser skips with no effects — proven by `test_claim_race_after_release_effects_once`).
The tracer stayed in enforce mode; no A6b transaction needed a registry row (no explicit
ranked row lock anywhere in the scheduler-owned transactions; verified by the full-suite
enforce runs in the final sweep).

## A6a event contract pin (OQ-5)

The pin IS present: `A6a-design-note.md` §3, "OQ-5 — the A6b trio's accepted contract"
(identifiers = model name + `schema_version "1.0"`), read from the main checkout before any
P7 code was written. Recorded verbatim:

- Common to all three: `summary_date: str "YYYY-MM-DD"` (claimed Bangkok date), `evaluated_at:
  UtcDateTime` (execution timestamp — derived from the injected clock, never SQL `now()`),
  `season_ids: [UUID] ≥1` (reporting scope: the non-cancelled V3 seasons the claim covers),
  `firing_id: UUID` (correlation identity — the `scheduler_firings` row), `link_path: str ≤200`
  (deep-link input; the renderer prefixes the configurable base URL).
- `BufferLowPayload`: `days_ahead: int≥0`, `target_days: int=3`, `alert_below_days: int=2` (fires
  iff `days_ahead < alert_below_days`; A6b's query owns the number).
- `SloBelowPayload`: `approved_count: int≥0`, `window_days: int≥1`, `required_numerator: int=5`,
  `required_denominator: int=4` (below SLO iff `required_denominator × approved_count <
  required_numerator × window_days` — cross-multiplied, no division; the validator asserts it),
  `catchup_count: int≥0`, `catchup_window_days: int=2`.
- `SummaryDailyPayload`: three closed blocks, each carrying its own availability —
  `health: {last_success_age_s: int≥0|None (None = never succeeded), interval_s: int≥1,
  healthy: bool, errors_24h: int≥0}`; `buffer: {available: bool, days_ahead: int≥0|None,
  target_days: int=3, alert_below_days: int=2, reason: "GATE_INACTIVE"|None}` with `days_ahead`
  present iff available and `reason` present iff not (the unavailable-metric representation);
  `slo` same shape with
  `approved_count/window_days/required_numerator/required_denominator/catchup_count/catchup_window_days`
  replacing `days_ahead`.

A6a build state at read time: `a6a-build-REPORT.md` exists (build in progress); the note's §3
is the accepted contract of record.

OQ-5 final state: **CLOSED for this build** by the pin above (pending-ruling row: the
orchestrator folds it into the note, per the brief).

## Findings (things A6b needs that others own, or that need a ruling)

1. **Empty reporting scope vs `season_ids ≥ 1`** (also under pending rulings): with no
   non-cancelled V3 season the pin cannot be satisfied; A6b claims the period without emitting
   (`actions["v3-summary"] = {"emitted": False, "scope": 0}`, proven by
   `test_empty_reporting_scope_emits_nothing`). If the orchestrator prefers an "empty scope"
   payload variant, that is an A6a schema question first.
2. **A6a's dispatcher-delivers-once fan-out half of S7** is A6a's to build (A6b emits only,
   transactionally); recorded as the rebase row above.
3. **The note's §4 summary row names `link_path` "deep-link input"** with the renderer
   prefixing a base URL; A6b emits `/summary/{claimed_date}` (stable, ≤200). If A6a/A5's
   renderer expects a different path shape, that lands at the rebase (my tests assert the
   field's presence/type, not the exact path text — the exact-path assertion is A6a's).
4. **`md_forbid_non_integer_numbers` vs `scheduler_ticks.report`**: the tick's `report`
   jsonb carries `FireReport.as_dict()`, whose `actions` may contain non-integer numbers if a
   handler ever puts one there (none does today — all integer counts). The guard would refuse
   the tick CLOSE (not the open), which is the correct fail-loud behavior; noting it so a
   later handler author is not surprised.
5. **The offline fake pod provider is in-memory per process** — cross-process recovery of the
   pod-lease ENSURE cannot work with fakes (B's `ensure_pod` sees "pod vanished"). A6b's
   dispatch sweep therefore skips `ensure_pod` when the lease already carries its `pod_id`
   (the durable binding is the pilot rule's proof; correct in production too). Recorded as a
   deliberate behaviour refinement inside A6b's own sweep, not a change to the component.

## Pending-ruling items

- **OQ-5 fold-in**: the pin above is recorded verbatim; the orchestrator folds it into
  `A6b-design-note.md` (per the brief's OQ-5 section).
- **Empty-scope emission** (finding 1): ruling optional; A6b's reading is the conservative
  one (never emit an invalid payload).
- **Workflow labels for the two new schedules** (see Deviations 1): the note's literal "V3"
  label is impossible against the byte-identical pinned registry tests; A6b used W11/W05.
  Confirm or re-pin the tests deliberately.

## Deviations

1. **Workflow label of the new schedules** (P3): the note §5 writes
   `Schedule("v3-daily-summary", "V3", …)` / `Schedule("llm-reconciler", "V3", …)`, but the
   byte-identical `tests/unit/pipeline/test_scheduling_registry.py` pins the workflow SET to
   the ten W labels and W12 to exactly the two janitors. Both cannot hold. A6b keeps every
   pinned test green and labels the new triggers with the closest W surfaces:
   `v3-daily-summary` → **W11** (analytics/reporting), `llm-reconciler` → **W05** (the
   reconciliation surface — structurally `w05-render-poll`'s sibling). No behaviour rides on
   the label.
2. **P4+P5 landed as one commit** (`70cccb8`): P4's interim claim-only INTENTS handlers were
   a strictly intermediate state that P5 immediately replaced in the same files; both
   packages' suites are green on the committed tree and the red branches exist for each
   (`wip/a6b-p4-red`; P5's cases were red within the P4 branch's own suite state before the
   wiring).
3. **`ensure_pod` skip on a bound lease** (finding 5): one-line refinement inside
   `_render_dispatch_sweep`, required for the N6R2-5 cross-process takeover and correct
   against real providers.
4. **Interim→final handler staging**: P3 shipped minimal claim-only bodies for
   `llm-reconciler`/`v3-daily-summary` so every package's tree was green (the contract
   set-equality needs every catalog schedule to claim); P5/P7 replaced them. No interim code
   remains at `d852424`.
5. **The takeover test's B recovers through the recovery pass** (A's PENDING intent), then
   B's own trigger sweep is a no-op — the assertion reads the recovery summary, which is the
   honest expression of "B recovers during A's in-flight dispatch".

## Drift found re-anchoring the note's line refs (note verified @ 7427100; this HEAD is ec6b96c)

| Note ref | Symbol at this HEAD | Real line |
|---|---|---|
| `service.py:113` fire | `TriggerScheduler.fire` | `:114` |
| `service.py:57-69` load_last_fired/record_fired | same | `:58-70` |
| `service.py:119-120` only filter | same | `:120-121` |
| `service.py:126-133` per-trigger failure containment | same | `:129-135` |
| `service.py:151` per-enqueue transaction | `_enqueue` | `:152` |
| `service.py:163-165` `_period` | same | `:164-166` |
| `service.py:219-238` cadence insert | `_w03_episode_cadence` insert | `:223-244` |
| `service.py:549` w09 selection | `_w09_publish_submit` select | `:566` |
| `service.py:624`/`:667` publish keys | `_period(...)` call sites | `:565`/`:691,698` |
| `service.py:696` `_w05_render_dispatch` | same | `:724` |
| `service.py:720-732` manifest scan | same | `:747-760` |
| `service.py:738` attempts_used | same | `:766-768` |
| `service.py:747-753` pod-lease claim | same | `:775-782` |
| `service.py:750` lease semantic key | same | `:778` |
| `service.py:755` ensure_pod | same | `:783` |
| `service.py:758-765` double-paid window | same | `:786-794` |
| `service.py:769` `_w05_render_poll` | same | `:798` |
| `service.py:821`/`:828` w12 janitors | same | `:854`/`:861` |
| `db.py:228-258` advisory_lock | same | `:227-259` |
| `events.py:69-144`/`:101-144`/`:126-144` append_event | same | `:70-145` |
| `events.py:171-172`/`:208` outbox lock | same | `:172`/`:208` |
| `rendering/janitor.py:153-163` `_lease_event` | same | `:153-164` |
| janitor `_evidence` `:166-179` | same | `:166-180` |
| janitor clean path `:351` | `_clean_lease` terminal `_lease_event` | `:417-423` |
| janitor lease-lifecycle sites `:396-538` | `_close_without_compute`/`_attach_stray`/`_mark_release_started` | `:462`, `:507`, `:525`, `:543` (+ late-pod `:609`, `:622`) |
| `janitor.py:236-269` candidate query | `_sweep_leases` | `:237-291` |
| `janitor.py:183-193` sweep() | same | `:183-193` |
| `scheduling/__main__.py:3-5,31,40-42` | same | `:1-9`, `:31`, `:40-42` |
| `registry.py:47-59` due/period_key, `:25` version | same | `:48-60`, `:25` |
| `X/contract/pipeline/test_scheduling_contract.py:32` | same | `:32` |

Net drift: `scheduling/service.py` +~62 lines (A1–A4 guards), `rendering/janitor.py` +~90 (the
V3 wait arm, late-pod adoption) — exactly the drift the brief predicted. All anchors
re-verified by symbol, not number.

## Final sweep (after the P7 commit; each command its own pytest under CPUQuota 45%)

| Group | Result |
|---|---|
| unit-1 `analytics api budget community` | **403 passed** (5:19) |
| unit-2 `core editing` | **561 passed** (20:52) |
| unit-3 `llm memberships` | **192 passed** (1:44) |
| unit-4 `pipeline publishing` | **371 passed** (2:15) |
| unit-5 `qa references registry` | **565 passed** (11:59) |
| unit-render-a (files a–p) | **218 passed** (3:01) |
| unit-render-b (routing files) | **91 passed** (0:45) |
| unit-render-c (t031/t045/tail files) | **186 passed** (8:07) |
| unit-6 `research review scaffold story` | **429 passed** (5:46) |
| unit-7 `testing_harness workers test_lock_tracer` | **216 passed** (2:11) |
| `tests/integration/v3` | sweep: **387 passed, 2 failed** (10:09); after the sweep round: **389 passed, 1 load-flake** (see below) |
| `tests/contract` | **484 passed** (5:27) |
| `make lint` | green (after the P7 commit) |

Unit total: **3232 passed, 0 failed** across the split (rendering split three ways — the
whole-directory run exceeded 10 minutes in A4's chain exactly as the brief warned).

### The integration/v3 failures (identified and resolved)

The sweep's `tail -1` hid the node ids; a re-run named them:

1. `test_discriminator.py::test_scheduler_selectors_exclude_v3_seasons` and
   `…::test_scheduler_selectors_still_serve_v1` — **real, mine, fixed** (`0105058`): A1's
   probes call the handlers directly with the pre-A6b signature; the restructure changed the
   contract to `(tick_id, raw, instant, report)` with the claim on the durable identity, so
   the probes now open one tick row and pass each selector its real current bucket (a
   placeholder token overflowed `period_start`'s arithmetic — buckets are interval-sized).
   The assertions are byte-unchanged. This file was missed by the targeted runs because
   nothing in it names the scheduler surface — the final sweep did its job. After the fix:
   `test_discriminator.py` **42/42**.
2. `test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues` — the
   **same load-flake A4 recorded** (a4-build-REPORT: fails only under the full-directory run
   at CPUQuota 45%, passes alone; A4's diff touched nothing there either). Reproduced here:
   failed in the sweep and in the file run, **passed alone in 18.8 s** on the first try.
   A6b's diff touches nothing in the worker/queue runtime path. Recorded, not chased —
   same verdict as A4.

## Notes for the reviewer

- No V1 timing test was adapted: `tests/unit/pipeline/test_scheduling_registry.py` is
  byte-identical (`git diff ec6b96c..d852424 -- tests/unit/pipeline/test_scheduling_registry.py`
  is empty); the contract test's assertion VALUES are untouched (only the state-source read
  swapped, per the note §2).
- `scheduling/__main__.py` is unchanged (the offline world build, one-shot, `only=`/signature
  preserved); A6b kept it exactly as today — production composition is A6c.
- The two-minute reconciler runs through A0's audited code untouched except an optional
  `guard` kwarg on `reconcile_due` (behaviour-identical when unset; `tests/unit/llm`
  169/169 green).

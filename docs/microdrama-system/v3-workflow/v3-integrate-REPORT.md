V3 INTEGRATE: DONE

# V3 integrate report — A4 + A5 + A6a + A6b on `feat/v3-integrate`

**Base SHA (`git rev-parse HEAD` at start, = A4's shipped head): `a04b62c46192dcbd5b60943e2fdf011c66b3b495`**

Branch heads merged (all three verified ancestors of HEAD, in order):

| Package | Branch | Head SHA | Merge commit |
|---|---|---|---|
| A5 (V3 UI shell) | `feat/a5-ui` | `28facdfc29b5aec64054b683cde0983541e1b5e1` | `d9c129d` |
| A6a (notifications outbox) | `feat/a6a-outbox` | `dd5bd1026227fd6b541076dcd4925b8afc4d8b92` | `ba8de79` |
| A6b (V3 scheduler) | `feat/a6b-scheduler` | `f7b813af262859686565bfb078f79f19b26228e5` | `f278b70` |

All three packages branched from `ec6b96c` (A4's pre-review head); A4's fix round
`ec6b96c..a04b62c` (core/v3_amendments.py, publishing/service.py, test_amendments_apply.py) is
the only content under the merges not owned by a package branch.

## Merge 1 — A5 (`d9c129d`)

**Conflicts: none.** A5's diff is purely additive (`review/v3_progress.py`,
`review/v3_ui.py`, `v3_*.html` templates, its tests, `contracts/v3.py` +149, `api/compose.py`
+14) and shares no file with A4's fix round. The one A4↔A5 interaction surface — A5's amendment
screens calling A4's confirm command that the fix round changed — was exercised explicitly.

Targeted tests (offline env, CPUQuota 45%, basetemp `/tmp/claude-0/v3-integrate-a5-basetemp`):

| Lane | Result |
|---|---|
| `make lint` | clean ("All checks passed!", 688 files already formatted) |
| `tests/unit/review/test_v3_tab_vector.py` + `tests/unit/api/test_composition.py` | **74 passed** (80 s) |
| A5's six integration files (`test_ui_progress_endpoint`, `test_ui_shell`, `test_ui_recovery`, `test_ui_costs`, `test_ui_amendments`, `test_a5_at7`) | **65 passed** (114 s) |
| `tests/integration/v3/test_amendments_apply.py` (A4 fix round ↔ A5 interaction) | **9 passed** (18 s) |
| `tests/contract` | **478 passed** (292 s) |

## Merge 2 — A6a (`ba8de79`)

**Conflicts: 1 file** — `src/microdrama/contracts/v3.py`, two regions:

1. `__all__` (both sides inserted alphabetically into the same region): resolved as the union,
   both sides' names, ruff-RUF022 order (27 entries in the merged region; A5's UI names and
   A6a's notification payload names interleaved alphabetically).
2. File tail after `AmendmentAppliedPayload` (both sides appended a section): resolved by
   keeping **both** sections — A5's "UI shell's typed progress surfaces" first, then A6a's
   "notification event registry's payload schemas" (two blank lines between). Verified:
   `NOTIFICATION_EVENT_SCHEMAS` = 14 names; both `TabVector` and `SummaryDailyPayload`
   importable from the merged module.

Everything else auto-merged (A6a's schemas/examples/VERSION, migration 0040, notifications/*
modules, registry.py/examples.py, lock_tracer.py, config.py, core/events.py dispatcher).

Targeted tests (basetemp `/tmp/claude-0/v3-integrate-a6a-basetemp`):

| Lane | Result |
|---|---|
| `make lint` | clean (703 files already formatted) |
| `tests/unit/contracts/test_v3_notification_events.py` + `tests/unit/core/test_core_outbox.py` (V1-unchanged proof) | **39 passed** (17 s) |
| A6a's five integration files (`test_outbox_fanout`, `test_notification_sender`, `test_notification_recovery`, `test_notification_messages`, `test_a6a_at13`) | **51 passed** (27 s) |
| `tests/integration/persistence/test_migrations.py` (0040 now on the migration path) | **17 passed** (48 s) |
| `tests/contract` (count pin 75, CONTRACT_VERSION 2.18.0) | **478 passed** (289 s) |

## Merge 3 — A6b (`f278b70`)

**Conflicts: 1 file** — `tests/integration/persistence/test_migrations.py`, 14 conflict
regions in three kinds:

1. `EXPECTED_TABLES` (both sides appended their comment + table rows at the same anchor):
   kept both blocks — `# A6a (0040)` notification_intents/notification_attempts, then
   `# A6b (0050)` scheduler_ticks/scheduler_firings/scheduler_effect_intents.
2. The version-head lists (3 multi-line head lists, the populated-upgrade multi-line list, 5
   single-line `migrate(dsn) == [...]` assertions): both sides added their number to the same
   list — resolved as ONE list/assertion carrying both, `"0040"` before `"0050"` (e.g.
   `["0032", ..., "0036", "0040", "0050"]`). The union kept the branches' semantics exactly;
   A6b's report predicted this ("A5's 0037–0039 and A6a's 0040–0049 will extend the same lists").
3. The file tail (both sides appended their own upgrade test function; git interleaved the two
   function bodies across three conflict chunks): rebuilt mechanically — resolved head kept
   through the shared anchor (`assert EXPECTED_TABLES <= _tables(dsn)` ending
   test_a4_0036), then A6a's `test_a6a_0040_notifications_upgrade` and A6b's
   `test_a6b_0050_scheduler_tables_upgrade` appended whole. Both functions verified
   **byte-identical** to their owning branches.

`src/microdrama/core/events.py` auto-merged to the correct union (both `OutboxHandler` (A6a)
and `append_event_once` (A6b) present, `__all__` carries both). All other A6b files
(scheduling/*, persistence/db.py, rendering/janitor.py, workers/janitor.py, llm/reconciler.py,
pipeline/world.py, test_scheduler_*.py, test_scheduling_contract.py, test_discriminator.py,
migration 0050) merged without conflict.

**Semantic follow-up (fix commit, proven by the merge):** each package's own upgrade test
asserted its migration is the sole tail (`migrate(dsn) == ["0040"]` inside A6a's function,
`== ["0050"]` inside A6b's). On the merged tree the 0036→head path applies both, so both
assertions fail (`test_a6a_0040_notifications_upgrade`,
`test_a6b_0050_scheduler_tables_upgrade` — exactly 2 failed, 20 passed in the targeted run).
These are not conflict hunks (each function auto-merged cleanly); they are exactly "a test
proves the merge broke something", fixed in `d62705e` — each list becomes
`["0040", "0050"]`, both green on re-run. The before/after row-survival comparisons each
test makes remain valid (each package's migration touches only its own new tables).

Targeted tests (basetemp `/tmp/claude-0/v3-integrate-a6b-basetemp`):

| Lane | Result |
|---|---|
| `make lint` | clean (708 files already formatted) |
| Scheduler suites + discriminator (`test_scheduler_singleton`, `test_scheduler_recovery`, `test_scheduler_calendar`, `test_scheduler_metrics`, `test_discriminator`) | **107 passed** (157 s) — includes A6b's OQ-5 pin tests (see AT-6) |
| `tests/integration/persistence/test_migrations.py` + `test_schema_catalog.py` | **2 failed, 20 passed** — exactly the two predicted to-head asserts (below); after fix `d62705e` both pass (**2 passed** on re-run) |
| `tests/contract` | **484 passed** (301 s) — A6b's expected count (478 + 6 scheduling-contract cases) |
| `tests/integration/pipeline/test_scheduler_driven_path.py` | **2 passed** (262 s) |

## Shared-registry reconciliation table

| Registry | A5 entries | A6a entries | A6b entries | Merged result |
|---|---|---|---|---|
| `contracts/v3.py` `__all__` | 13 UI names (TabVector, TabStatus, TabProgress, TabPrimaryAction, BudgetStateV3, EpisodeBoardRow, ReleaseTodayRow, V3SeasonProgress, WaitingItem, WaitRow, …) | 18 notification names (GateWaitingPayload … SummaryDailyPayload, BufferBlock, SloBlock, SchedulerHealthBlock, LlmRouteProbeBlock, …) | — | union, 31 names added, alphabetical |
| `contracts/v3.py` payload sections | UI progress surfaces section (+141 lines) | notification payload schemas section (+349) | — (emits only; A6a's models are the contract) | both sections, A5's then A6a's |
| `V3_CORE_PAYLOADS` (registry.py) | — | +13 payload models | — | 62 → 75 (A6a's number holds; contract count pin 75 green) |
| `V3_VALID_BUILDERS` / invalid cases (examples.py) | — | +13 builders + 1 variant; +15 invalid | — | as A6a built |
| CONTRACT_VERSION | — | 2.17.0 → 2.18.0 (+ regenerated schemas) | — | 2.18.0; contracts-check implicit in contract lane |
| `NOTIFICATION_EVENT_SCHEMAS` per-name registrations | — | 12 bot + 2 ops-edge names | — (must ACCEPT A6b's emitted bytes — AT-6) | A6a's registrations; A6b's pin tests prove the bytes |
| migrations | none (owns 0037–0039, created 0) | `0040_v3_notifications.sql` | `0050_v3_scheduler_periods.sql` | no duplicate numbers; 0040/0050 byte-identical to owners |
| `EXPECTED_TABLES` (test_migrations.py) | — | +2 tables (0040) | +3 tables (0050) | both blocks, 5 new tables |
| version-head lists / `migrate(dsn)` assertions (test_migrations.py, 9 sites) | — | +"0040" (5 of them; +3 head lists + populated-upgrade) | +"0050" (all 9 sites per its report) | every list carries `"0036", "0040", "0050"` |
| `test_migrations.py` tail upgrade tests | — | `test_a6a_0040_notifications_upgrade` | `test_a6b_0050_scheduler_tables_upgrade` | both functions, byte-identical |
| `core/events.py` `__all__` | — | `OutboxHandler` | `append_event_once` | both |
| `core/events.py` body | — | dispatcher fan-out (`handlers` kwarg) | `append_event_once` after `_event_from_row` | both, auto-merged |
| `tests/lock_tracer.py` TABLE_RANKS | — | notification_intents/attempts as LEAF | — (A6b: no rows needed) | A6a's rows |
| job specs (`test_job_specs`) | — | no edit (sender is a process) | no new job types (scheduler claims, not jobs) | **no edit** — AT-5 |
| `api/compose.py` | +1 UI router registration + jobs/clock/amendments wiring | — (composition via notifications/composition.py) | — | A5's only |
| scheduling registry (W labels) | — | — | `v3-daily-summary` (W11), `llm-reconciler` (W05); registry v2, SCHEDULES_VERSION "2" | A6b's |

## Migration list check

Merged `microdrama/migrations/` tail: `... 0034, 0035, 0036_v3_amendments.sql,
0040_v3_notifications.sql, 0050_v3_scheduler_periods.sql`. No duplicate numbers (checked by
number extraction + uniq -d: empty). `0040` byte-identical to `feat/a6a-outbox`, `0050`
byte-identical to `feat/a6b-scheduler`, no `0037–0039` files — exactly matching A5's branch
(A5's report: "A5 plans zero migrations"). No migration renumbered.

## Known open (operator rulings pending — NOT fixed here, per the brief)

1. **A5** `review/v3_ui.py:239` — ordinary FAILED jobs render "no UI action"; no retry path
   for them (A5 chain report, 1 BLOCKING open; "ship and card" default).
2. **A6a** `notifications/sender.py:157` — after AMBIGUOUS → flagged retry → 429, later
   attempts carry `possible_duplicate=False` (A6a chain report, 1 BLOCKING open).

## Full sweep

Lane 1 (lint + unit, one pytest per group, offline env, CPUQuota 45%, basetemp
`/tmp/claude-0/v3-integrate-sweep-unit-basetemp`):

| Group | Result |
|---|---|
| `make lint` | clean (708 files already formatted) |
| contracts + scaffold + analytics + api | **125 passed** (87 s) |
| core | **455 passed** (238 s) |
| editing | **106 passed, 1 warning** (894 s) |
| llm + memberships | **192 passed** (100 s) |
| pipeline + publishing | **371 passed** (132 s) |
| qa + references + registry | **565 passed** (672 s) |
| rendering a–p (15 files) | **218 passed** (173 s) |
| rendering routing (6 files) | **91 passed** (40 s) |
| rendering t031/t045/v2 (21 files) | **214 passed** (470 s) |
| research + review + scaffold + story | **495 passed** (416 s) |
| testing_harness + workers + test_lock_tracer.py | **216 passed** (130 s) |

(budget and community run in lane 2 — the first split mirrored A6b's unit-1 grouping
incompletely; both dirs are covered before the sweep is called done. `scaffold` ran in two
groups by construction; its count is deduplicated in the total below.)

Lane 2 (basetemp `/tmp/claude-0/v3-integrate-sweep-l2-basetemp`):

| Group | Result |
|---|---|
| budget | **237 passed, 1 warning** (133 s) |
| community | **69 passed** (83 s) |
| AT-6 pin tests by name (4 node ids) | **4 passed** (11 s) |
| `tests/integration/v3` (whole dir) | **519 passed** (734 s) — **no AT-8 flake this run** |
| `tests/contract` (whole dir) | **484 passed** (306 s) |
| `tests/integration/pipeline` (whole dir) | **53 passed** (745 s) |

**Full-sweep totals: `tests/unit` 3,345 passed, 0 failed** (sum of the 13 groups = 3,354,
minus the 9 scaffold tests that ran in two groups by construction — collect-only verified at
9); `tests/integration/v3` 519 + `tests/contract` 484 + `tests/integration/pipeline` 53 —
**4,401 tests green, 0 failed, no known-red waivers needed** (AT-8 did not flake; no
`ffmpeg failed:` watchdog kill appeared). `make lint` clean in both lanes (708 files
formatted). The two `1 warning` lanes (editing, budget) are warnings, not failures —
unchanged behavior from the package branches' own sweeps.

## Acceptance tests

- **AT-1** PASS — `git log --merges --first-parent --format=%s a04b62c..HEAD` lists exactly
  three merges in order A5 (`d9c129d`), A6a (`ba8de79`), A6b (`f278b70`);
  `git merge-base --is-ancestor` holds for `feat/a5-ui`, `feat/a6a-outbox`, `feat/a6b-scheduler`.
- **AT-2** PASS — no duplicate migration numbers; 0037–0039 absent (as on A5's branch, which
  created none); `0040` and `0050` byte-identical to their owning branches; `tests/contract`
  (migration + catalog contracts) **484 passed**.
- **AT-3** PASS — `make lint` clean; full `tests/unit` **3,345 passed, 0 failed**;
  `tests/integration/v3` **519 passed** (AT-8 as the allowed red was not needed — the whole
  dir passed) + `tests/contract` **484 passed**.
- **AT-4** PASS — `tests/integration/pipeline` **53 passed** (the chain never ran it for
  A4–A6b; first full run here).
- **AT-5** PASS — `tests/contract/contracts/test_states_routes_jobs.py::test_job_specs`
  **1 passed** by name (and green inside every contract lane: 478/478/484).
- **AT-6** PASS — A6b's four named OQ-5 pin tests
  (`test_summary_emitted_once_per_period_with_the_pinned_fields`,
  `test_breaching_fires_both_alerts_once_nonbreaching_fires_none`,
  `test_gated_scope_reports_unavailable_and_alerts_nothing`,
  `test_emission_is_atomic_with_the_claim`) **4 passed** by name on the merged tree, with
  A6a's registrations live in the same process — the emitted bytes validate against A6a's
  per-name schemas, both inside the 107-test scheduler suite and standalone.

## Fix commits

1. `d62705e` `fix(microdrama): v3-integrate - the two package upgrade tests asserted their own
   migration was the sole tail` — the two to-head lists become `["0040", "0050"]` (proven by
   the A6b targeted lane: exactly those two failed; both green on re-run).

## NEEDS RULING entries

None.

## Resume here

**Nothing left for the builder.** `feat/v3-integrate` (worktree
`.scratch/v3-integrate`) holds: base `a04b62c` → merge A5 `d9c129d` → merge A6a `ba8de79` →
merge A6b `f278b70` → fix `d62705e` (HEAD, tree clean, never pushed). Every targeted lane and
the full sweep are green (4,401 sweep tests, 0 failures, no waivers needed); AT-1…AT-6 all
PASS; no NEEDS RULING entries. Awaiting the orchestrator's gate (`make check`) and the
review; the two operator rulings (A5 `v3_ui.py:239`, A6a `sender.py:157`) stay open by
instruction and are recorded above.

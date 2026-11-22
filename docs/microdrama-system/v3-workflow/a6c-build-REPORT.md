# A6c build report — production compositions, qualifications, final shell pilot

A6c: ALL PACKAGES DONE

**Base SHA (`git rev-parse HEAD` at start): `d62705efa4f71a9a4229fce7b70b04c344db1bbb`**
(branch `feat/a6c-prod`, worktree `.scratch/a6c-prod`, from the v3-integrate head; matches
the brief's `d62705e`.)

## Status

| Package | What | Commit | Status |
|---|---|---|---|
| P0 | `A6c-design-note.md` (main checkout, orchestrator commits) | — | done (v1.0) |
| P1 | migration `0060_v3_provider_qualifications.sql` + catalog + A-T16 test | `ed70a66` | done |
| P2 | qualification reader + startup/dispatch enforcement + tests | `7a66779` | done |
| P3 | `build_production_world` + serve/worker roles + tests | `825b129` | done |
| P4 | scheduler/sender roles + tests | `1ae4271` | done |
| P5 | serve readiness + Settings interval + tests | `f75c05b` | done |
| P6 | `make v3-pilot` + `test_v3_pilot.py` + runbook section | `fdc3c1c` | done |
| P7a | `test_serve_entries.py` flag parsing extension | `7575c63` | done |
| P7b | second A6a pre-A6c-hook pin updated | `1b09b8c` | done |
| P7 | end-to-end + V1-unchanged sweep + this report | — | done |

Migration tail re-audit at start: `0036_v3_amendments.sql, 0040_v3_notifications.sql,
0050_v3_scheduler_periods.sql` — as the brief expects; 0060–0069 are A6c's.

## Resume here

**Nothing left for the builder.** `feat/a6c-prod` holds `d62705e` → P1 `ed70a66` → P2
`7a66779` → P3 `825b129` → P4 `1ae4271` → P5 `f75c05b` → P6 `fdc3c1c` → P7a `7575c63`
→ P7b `1b09b8c` (HEAD, tree clean, never pushed, no rebase/merge). Every package's red
line sits on its `wip/a6c-p<N>-red` scratch branch; the design note is at v1.3. The full
sweep is green (4,442 tests, 0 failed — the table below); `make lint` clean; `make
v3-pilot` ran twice green (P6 and the final sweep). Awaiting the orchestrator's gate
(`make check` + V1 `make pilot`) and the review; the cards→A6c merge notes are in the
Shared-registry section.

## Red/green lines

- **P1** red: `tests/integration/persistence/test_migrations.py::test_a6c_0060_provider_qualifications_upgrade`
  FAILED (`migrate(dsn) == ["0060"]` — no 0060 on disk) at scratch commit `ab2b1c2`
  (`wip/a6c-p1-red`), cherry-picked to the build branch as `a2e3c35`. (First red run also
  caught a seeding bug in the test itself: a duplicate Gate 1 approval — fixed before the
  recorded red.)
- **P1** green: the same node id **1 passed** (5.9 s) with migration 0060 in place; the full
  `test_migrations.py` + `test_schema_catalog.py` lanes **23 passed** (56 s); `make lint`
  clean after one ruff-format pass.
- **P2** red: `tests/integration/v3/test_production_composition.py` — all 10 cases FAILED
  (`ModuleNotFoundError: microdrama.pipeline.production`) at scratch commit `5958317`
  (`wip/a6c-p2-red`), cherry-picked to the build branch.
- **P2** green: `test_production_composition.py` **10 passed** (11.5 s) +
  `tests/unit/scaffold` **10 passed** (incl. the new gateway-parameter test); `make lint`
  clean after one ruff-format pass.
- **P3** red: the 11 new cases in `test_production_composition.py` FAILED (no
  `build_production_world`, no `--composition`, no role checks) at scratch commit `0aa887a`
  (`wip/a6c-p3-red`), cherry-picked to the build branch.
- **P3** green: `test_production_composition.py` **23 passed**; with
  `tests/unit/api/test_serve_entries.py` + `tests/unit/api/test_composition.py` **42
  passed** in one run, then **53 passed** after the format fix; the A-T8 lanes suite
  (`tests/integration/v3/test_runtime_lanes.py`, unedited) **15 passed** — the no-flag
  staging worker path is behaviour-identical through the real CLI. `make lint` clean.
- **P4** red: the 7 new scheduler/sender/QualifiedTransport cases FAILED at scratch commit
  `2e8f002` (`wip/a6c-p4-red`), cherry-picked to the build branch. (The cold-boot and
  no-flag cases passed vacuously before the flag existed — the head-refusal red proves the
  production path was not wired.)
- **P4** green: `test_production_composition.py` **33 passed**; neighbours
  `test_scheduler_driven_path.py` + `test_notification_sender.py` +
  `test_notification_recovery.py` + `test_a6a_at13.py` **33 passed, 1 failed** — the 1 was
  A6a's own pin of the pre-A6c hook (`build_sender(…, "production")` raises `NotAvailable`
  "until A6c wires it"), updated to assert the A6c wiring (shared-test edit, listed below);
  re-run **9 passed**. `make lint` clean after one format pass.
- **P5** red: `test_config.py::test_scheduler_health_interval_default_and_env` +
  the two readiness cases in `test_production_composition.py` FAILED at scratch commit
  `335ab35` (`wip/a6c-p5-red`), cherry-picked to the build branch.
- **P5** green: `test_production_composition.py` + `test_config.py` + `tests/unit/api`
  **76 passed**; the contract lane **483 passed, 1 failed** (`test_version_file` pins the
  literal version — updated to 2.19.0, shared edit; the generated-contracts file re-run
  **8 passed**; the whole lane re-runs in P7). `make lint` clean after one format pass.
- **P6** red: `tests/integration/v3/test_v3_pilot.py` — both cases FAILED (no
  `microdrama.pipeline.v3_pilot`) at scratch commit `c98b352` (`wip/a6c-p6-red`),
  cherry-picked to the build branch.
- **P6** green: `test_v3_pilot.py` **2 passed** (20 s) — the full scenario through the
  real composed pieces (real A2 season command, real A1 STORY LOCK decision with a
  registered test handler driving the real episode-creation helper, 4 test jobs drained
  by a real worker subprocess, one scheduler fire whose daily summary becomes the bot
  event, outbox → intent → sender tick → 1 fake-transport delivery, A5 shell Home +
  progress at 200 through a real owner login). **`make v3-pilot` invoked once**: 8
  stages, 0 failed, `out/v3-pilot/run-report.json` written with `mock_run: true`.
  `make lint` clean.
- **P7** sweep (final tree, offline env, CPUQuota 45 %, basetemp `/tmp/claude-0/a6c-basetemp`):
  every lane below green; the A-T16 re-proof at head **23 passed** (migrations + catalog);
  `make v3-pilot` in the final sweep: **8 stages, 0 failed**.

## A-T15..A-T17 clause → test mapping

**A-T15 — "Each production role fails closed per dependency; expired qualification
refused; the scheduler starts without its own health; staging is unchanged"**

| Clause | File::case |
|---|---|
| serve fails closed per dependency (store, DB) | `test_production_composition.py::test_serve_production_fails_closed_on_dependencies` |
| worker fails closed per dependency (DB, head, store) | `…::test_worker_production_fails_closed_per_dependency`, `…::test_migrations_head_check_names_missing_versions` |
| worker gateway dependency only when LlmStep is enabled | `…::test_worker_production_gateway_dependency_only_when_llm_is_enabled`, `…::test_role_dependency_matrix` |
| scheduler fails closed (DB + head are its only deps) | `…::test_scheduler_production_fails_closed_on_head` |
| sender fails closed (DB + head; credentials per the existing pre-check) | `…::test_sender_production_fails_closed_on_head`, `…::test_sender_production_telegram_refuses_without_a_qualification` |
| expired qualification refused (== missing; latest row governs) | `…::test_expired_qualification_refused_exactly_like_a_missing_one`, `…::test_boundary_currency_window_is_inclusive_of_qualified_at_exclusive_of_expires_at` |
| expired qualification refused at the dispatch seam | `…::test_dispatch_blockers_name_an_expired_provider`, `…::test_qualified_transport_sends_only_while_the_row_is_current` |
| wrong configuration hash refused | `…::test_wrong_configuration_hash_is_a_missing_identity` |
| unenabled provider merely disabled | `…::test_unenabled_provider_is_merely_disabled_even_with_an_expired_row`, `…::test_no_provider_is_enabled_under_offline_settings` |
| the scheduler starts without its own health | `…::test_scheduler_production_cold_boot_without_its_own_health` |
| staging is unchanged (worker) | `…::test_worker_without_the_flag_still_runs_the_staging_test_world` + the unedited A-T8 lanes suite `test_runtime_lanes.py` (**15 passed**) |
| staging is unchanged (serve) | `…::test_serve_without_the_flag_keeps_the_staging_guard`, `test_serve_entries.py` (extended, all previous cases unedited) |
| staging is unchanged (scheduler, sender) | `…::test_scheduler_no_flag_path_is_unchanged`, `…::test_sender_no_flag_path_is_unchanged` |
| staging readiness never blocks on scheduler | `…::test_staging_readiness_never_reports_or_blocks_on_scheduler` |
| production refuses test handlers (phase-A §2.7) | `…::test_worker_production_refuses_the_test_world_seam` |

**A-T16 — "Migrations 0028+ apply on a populated V1 database; every new table is guarded
and in the catalog; applied migrations unchanged"**

| Clause | File::case |
|---|---|
| 0060 on a populated V1 database, every row compared, checksums unchanged | `test_migrations.py::test_a6c_0060_provider_qualifications_upgrade` (re-proven at head in P7) |
| the earlier upgrade chain still applies (0028+ on V1 shapes) | the suite's `test_upgrade_preserves_existing_data`, `test_v2_contract_document_migration_and_json_readback`, the 0002/0003-era to-head tests, `test_a4_0036_amendments_and_supersessions_upgrade`, `test_a6a_0040_notifications_upgrade`, `test_a6b_0050_scheduler_tables_upgrade` — all green in the P7 re-run |
| every new table guarded | the 0060 test's guard battery (identity-immutable, DELETE, TRUNCATE, trigger installation) |
| every new table in the catalog | `EXPECTED_TABLES` superset in the 0060 test + `test_schema_catalog.py` (auto-covers `provider_qualifications`) |

**A-T17 — "`make check` + V1 `make pilot` green; `make v3-pilot` runs the shell end to end
with test handlers"**

| Clause | File::case |
|---|---|
| `make v3-pilot` end to end with test handlers | `test_v3_pilot.py::test_v3_pilot_runs_the_shell_end_to_end` + the target invoked offline (**8 stages, 0 failed**) |
| the pilot refuses anything non-offline | `test_v3_pilot.py::test_v3_pilot_refuses_any_non_offline_environment` |
| `make check` + V1 `make pilot` | the **orchestrator's gate** (per the brief, not run here): the builder proves `tests/unit` (split), `tests/integration/pipeline`, `tests/integration/v3`, `tests/contract`, `make lint` — the numbers below |

## Shared-registry edits

- **P1** `tests/integration/persistence/test_migrations.py`: `EXPECTED_TABLES` + the
  `# A6c (0060)` row `provider_qualifications`; the 11 version-head sites (4 multi-line
  lists, 7 single-line `migrate(dsn) == […]` assertions incl. the A4/A6a/A6b upgrade
  tests' own tails) each gain `"0060"`; the new tail test
  `test_a6c_0060_provider_qualifications_upgrade`.
- **P2** `S/config.py`: the `llm_gateway_socket` + `llm_expected_policy_identity` fields
  (A6c section) and their two `from_env` keys.
  `X/unit/scaffold/test_config.py`: extended with
  `test_llm_gateway_parameters_default_and_env`.
- **P3** `S/api/compose.py` (`build_components`): + the optional `queue_probe` parameter
  (default `None` — staging unchanged) + the `ReadinessProbe` import from `.app`.
- **P4** `S/notifications/__main__.py` (the v3-cards overlap — **every line**):
  - module docstring lines 9–12: "``--composition production`` is A6c's wiring; until
    then it fails closed with a named error." → "…is A6c's wiring: the sender role checks
    (DB at the migration head) and the qualification gate for the live transport
    (``pipeline.production.production_sender_transport``)."
  - `build_sender` docstring: "offline (fake transport) today, production is A6c's." →
    "offline (fake transport) | production (A6c)."
  - `build_sender` body: the `NotAvailable` import removed; the `production` arm's
    `raise NotAvailable(…)` block replaced by the import of
    `production_sender_transport` + `transport = production_sender_transport(db, settings)`
    (6 lines → 7 lines, the whole arm).
  - `main`: `migrate(dsn)` → guarded by
    `if os.environ.get("MICRODRAMA_SKIP_MIGRATE") != "1":` with a 3-line comment (honoured
    exactly as serve/worker honour it; unset = today's behaviour).
  - No other line of the file changed (the `--composition` argparse block is A6a's own,
    untouched).
- **P4** `X/integration/v3/test_a6a_at13.py::test_at13_no_approval_path_and_no_ingress`:
  the final block's `pytest.raises(NotAvailable, match="A6c")` (A6a's pin of the pre-A6c
  hook) → asserts the production arm composes the sender under offline Settings; the now
  unused `NotAvailable` import removed.
- **P5** `S/contracts/routes.py` `ReadinessView` + the additive `scheduler` field;
  `S/api/app.py` `AppComponents` + `scheduler_probe`, `ready()` reporting + the
  not-UNAVAILABLE readiness rule; `S/api/compose.py` `build_components` + the
  `scheduler_probe` passthrough; `contracts/` regenerated (VERSION 2.19.0; 53 files —
  every schema `$id` bumps with the version + `ReadinessView.schema.json`'s new field);
  `X/contract/contracts/test_generated_contracts.py` version pin 2.18.0 → 2.19.0;
  `S/config.py` + `scheduler_health_interval_s` (+ env).
- **P6** `Makefile`: the `v3-pilot` target + its comment block (help text unchanged
  otherwise); `runbooks/pilot.md`: the appended v3 section. New files:
  `S/pipeline/v3_pilot.py`, `X/integration/v3/test_v3_pilot.py`.
- **P7a** `X/unit/api/test_serve_entries.py`: extended (additive cases only) with
  `test_worker_composition_flag_defaults_to_offline_and_refuses_unknown_values` and
  `test_serve_composition_flag_defaults_to_offline_and_refuses_unknown_values`.
- **P7b** `X/integration/v3/test_notification_messages.py::
  test_the_default_composition_is_the_fake_transport`: the second A6a pin of the
  pre-A6c hook (`NotAvailable` "A6c") → asserts the production arm composes the fake
  transport under offline Settings; the now-unused `NotAvailable` import removed.

## LOCK-ORDER v1.4 proposals

**None.** As the factmap §6 A6c row expects: A6c declares no new locks. Every A6c
transaction is either a plain readonly read (the qualification reader, the readiness
probes, the head check) or a composition-time check that runs before any transaction
taking LOCK-ORDER v1.3 ranks. The pilot composes existing packages only (A1/A2 commands,
A6a outbox, A6b scheduler, A3 worker lanes) and inherits their orders. No A6c path
needed an order v1.3 cannot express; no waiver, no rank question arose. **v1.4 needs no
A6c rows.**

## Migration receipt

- Numbers A6c owns: 0060–0069. Exactly one used: **`0060_v3_provider_qualifications.sql`**
  (sha256 of the committed file:
  `2102a514ec12796c19f98ab420be07673d6e95e6a3e9337269f36b4caf7d0fda`).
- Tail re-audit at start (`d62705e`): `0036_v3_amendments.sql, 0040_v3_notifications.sql,
  0050_v3_scheduler_periods.sql` — matches the brief. No 0037–0039 exist; no renumbering;
  applied migrations 0001–0050 byte-untouched (the upgrade test proves the checksums).
- No second migration was needed.

## Drift, deviations, findings, pending rulings

**Drift found re-anchoring the brief's line refs (all at `d62705e`, none material):**
serve `_staging_guard` :36 (brief ~:30), `_build_world` :48 (~:43), `_build_app` :60
(~:57); worker `_world` :46 ✓; scheduling `del argv` :23 (~:29), offline build :40 (~:40) ✓;
notifications `build_sender` :24 (~:27), production arm :33-39 (~:43), credential pre-check
:76 (~:61); world `build_pipeline_world` :394 ✓; migrate `applied` :72 ✓ / `migrate` :80 ✓;
step `require_llm_route` :630 (brief cites the gate ~:638; `GatewayUnhealthy` :88 ~:89);
metrics `health` :163 (symbol match); config Settings :43 (brief ~:48), `require_effect`
:115 ✓; worker_children `factory` :529 ✓; Makefile `check` :56 ✓ / `pilot` :62 ✓.

**Deviations (all recorded in the design note §10 as well):**
1. The gateway Settings parameters (`llm_gateway_socket`,
   `llm_expected_policy_identity`) landed in P2, not P5 — the gateway's
   configuration-hash identity needs them the moment the gate exists (note v1.1).
2. The integer-numbers guard on 0060 is installed per the M/0017 pattern but is vacuously
   satisfied (no numeric/jsonb column); the A-T16 test proves installation, not violation
   (note v1.1).
3. The production composition wires a **queue readiness probe** over the durable jobs
   table (staging wires none — unchanged); `build_components` gained an optional
   `queue_probe` parameter, default None (note v1.2). Without it, production /ready could
   never report ready (staging's /ready reports not-ready on the queue component today).
4. `build_production_world` composes **storeless** for the scheduler
   (`with_store=False`: no store, no review service) — spec §9.2.2's "the object store is
   a serve/worker dependency" made literal.
5. The sender entry now honours `MICRODRAMA_SKIP_MIGRATE` exactly as serve/worker do (the
   offline path with the variable unset is unchanged); without it the arm's
   migrations-at-head check was unreachable through the real CLI.
6. A6a's `test_a6a_at13.py` pin of the pre-A6c `NotAvailable` hook was updated to assert
   the A6c wiring (the hook it pinned is the one the brief told A6c to replace).
7. `serve --composition production` applies to the `serve` command only;
   `create-owner` stays the staging bootstrap tool (a production owner bootstrap is G's
   activation checklist).
8. The pilot seeds the planning track to `PLANNED` before the STORY LOCK gate (A1 ships no
   plain planning edges — `AVAILABLE_PLANNING_EDGES` is empty; every A1/A2 test seeds the
   track the same way). The gate edge itself (PLANNED → STORY_LOCKED via the DECIDED
   event) is the real A1 path.
9. P3's brief line "`X/unit/api/test_serve_entries.py` extended for the new flags' parsing
   and defaults" landed in P7a (`7575c63`) rather than P3 — the parsing cases initially
   lived in `test_production_composition.py` (where they remain as behaviour proofs); the
   serve_entries file now carries the pure parsing cases as the brief names them.

**Findings (things A6c needs that others own):**
1. **Staging /ready can never report ready** (`queue` is `NOT_CONFIGURED` because no
   staging composition wires a queue probe — `api/app.py`'s is_ready requires all four
   components OK). Pre-existing, unchanged by A6c; production now wires the probe. Card
   candidate for whoever owns the staging drills' readiness expectations.
2. **`TriggerScheduler.fire` reads `world.fakes.clock`** (`scheduling/service.py:183`)
   when `now` is not passed — the production scheduler must pass `now=` explicitly (A6c
   does; the field name is the A6b-era shape). A6b/G may want a `world.clock` accessor.
3. **The scheduler's recovery pass** would touch `world.gpu_janitor` for a pending
   `gpu_janitor_sweep` effect intent; the production world has no gpu_janitor (absent
   until D). A production database cannot carry such intents (the production trigger set
   never opens them; staging databases are not production), but G's completion should
   give the recovery pass an explicit absent-capability path rather than relying on that
   separation.
4. **`ReadinessView.scheduler` is additive but visible**: staging /ready payloads gain
   `"scheduler": "NOT_CONFIGURED"` (contract 2.19.0). No consumer pins the payload keys;
   recorded for the cards→A6c merge regardless.

**Pending-ruling items:** none — nothing in A6c needed a decision the spec and note
could not carry.

## V1-unchanged proofs (P7)

- `git diff d62705e..HEAD --stat -- tests/unit/api/test_composition.py` → **empty** (the
  file is untouched); `test_serve_entries.py` extended only (previous cases byte-identical
  — the P7a diff is purely additive tests).
- The no-flag entry-point behaviours: the four staging-unchanged cases in
  `test_production_composition.py` + the A-T8 lanes suite (15 passed, file unedited) +
  `test_serve_entries.py` (21 passed with the additions) + `test_composition.py` (green,
  unedited).
- V1 `make pilot` and `make check` are the orchestrator's gate, not run here per the
  brief.

## Final sweep (P7)

Offline env, CPUQuota 45 %, `--basetemp=/tmp/claude-0/a6c-basetemp`, every command under
10 minutes (editing and the v3/pipeline dirs split by file/half).

| Lane | Result |
|---|---|
| `make lint` | clean (712 files formatted, 0 check errors) |
| unit: contracts + scaffold + analytics + api | **129 passed** (85 s) |
| unit: core | **455 passed** (236 s) |
| unit: llm + memberships | **192 passed** (102 s) |
| unit: pipeline + publishing | **371 passed** (135 s) |
| unit: community + budget | **306 passed, 1 warning** (207 s) |
| unit: qa + references + registry | **565 passed** (695 s) |
| unit: research + review + story | **486 passed** (409 s) |
| unit: editing (4 parts) | **106 passed, 1 warning** (247+547+48+109 s) |
| unit: rendering (5 parts) | **523 passed** (174+41+378+53+60 s) |
| unit: testing_harness + workers + lock tracer | **216 passed** (124 s) |
| integration/pipeline (3 parts) | **53 passed** (409+256+78 s) |
| integration/v3 (4 halves) | **556 passed** (252+179+316+112 s; the half-2 run's 1 failure was the P7b A6a pin, fixed and the file re-run 10 passed) |
| contract | **484 passed** (308 s) |
| migrations + catalog (A-T16 at head) | **23 passed** (56 s) |
| `make v3-pilot` (final sweep) | **8 stages, 0 failed** |

**Totals: `tests/unit` 3,349 passed, 0 failed** (integrate's 3,345 + 4 new config/flag
cases); **`tests/integration/v3` 556** (integrate's 519 + 33 production-composition + 2
pilot + 2 messages re-counts); **`tests/integration/pipeline` 53**; **`tests/contract`
484** (2.19.0 pin) — **4,442 tests green, 0 failed.** The two `1 warning` lanes (budget,
editing) are warnings, not failures — unchanged from the integrate sweep. `make check` and
V1 `make pilot` remain the orchestrator's gate.

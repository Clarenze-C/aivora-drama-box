# A6c design note — production compositions, qualifications, the final shell pilot

**Version 1.0, 21 Nov 2026. Author: GLM build (with the diff). Status: authority for the A6c
build once committed by the orchestrator; updated before every package commit as drift is
found (changes recorded in §10).**

Sources: phase-A-spec.md §9.2 (AC-21), §9.1 items 3–5, §2.7, §1, §6; phase-A0-spec.md §5.7,
§7; phase-G-spec.md §0, §3.1 (boundary); SPEC-v3.md §1, §10.6, §10 row A; LOCK-ORDER.md v1.3;
lock-factmap.md §6 A6c row; A6a-design-note.md §6–7; A6b-design-note.md §6; the merged tree at
`d62705e` (v3-integrate-REPORT.md). This note cites those by section/rank and never restates
them.

## 1. What A6c ships (and the G boundary)

A6c ships: `--composition` selection on the four role entry points; role-specific startup
dependencies with fail-closed exits; `build_production_world` (phase-A §2.7: refuses
test-handler injection); `provider_qualifications` (migration 0060) with expiry enforcement at
startup and dispatch; serve readiness consuming A6b health; the Settings composition
parameters (A6b OQ-2); `make v3-pilot`.

A6c does **not** ship (G §3.1 completes in place, later): per-provider live switches
(default-off) and the startup-vs-dispatch completion matrix beyond the qualification expiry
check; CPU-quota deployment units; `ProductionCompositionV3`; the qualification *procedure*
(A0 §7 — no live call, ever); any adapter/selector/pipeline machinery (C/D/F); UI changes
(A5); scheduler behaviour (A6b); outbox/sender behaviour (A6a). Mode honesty (production
refusing `OFFLINE_MOCK`) is G's, not A6c's: the A6c production composition runs under any
execution mode, and the effect switchboard (`Settings.require_effect`, A0 §5.7's gate) keeps
refusing whatever the mode refuses — under `OFFLINE_MOCK` no provider is enabled and the
composition starts empty (the correct skeleton state, phase-G §0).

## 2. The composition matrix (phase-A §9.2.2–9.2.3)

| Role | entry point | DB reachable | migrations at head | object store | gateway (if LlmStep enabled) | scheduler freshness |
|---|---|---|---|---|---|---|
| serve | `S/api/serve.py` | ✓ | ✓ | ✓ | — | **readiness only** (§8; never blocks startup) |
| worker | `S/api/worker.py` | ✓ | ✓ | ✓ | ✓ | — |
| scheduler | `S/scheduling/__main__.py` | ✓ | ✓ | — | — | **never** (a cold boot with zero ticks, stale ticks or absent metrics still fires) |
| sender | `S/notifications/__main__.py` | ✓ | ✓ | — | — | — |

- **DB reachable**: `SELECT 1` on the composition's own pool.
- **Migrations at the expected head**: the discovered head of the running code
  (`persistence/migrate.discover()[-1].version`) is applied and every applied version is
  known+unchanged (`migrate()` already raises for unknown/changed; the explicit check catches
  `MICRODRAMA_SKIP_MIGRATE=1` against a stale database and names the missing versions).
- **Object store**: `settings.object_store_root` is set and is an existing directory
  (production never auto-creates a mistyped root — that would be silent degradation).
- **Gateway (worker only)**: checked only when LlmStep is enabled (§4); the check is A0
  §5.7's own gate `require_llm_route(settings, client, expected_policy_identity=…)` with the
  socket from `Settings.llm_gateway_socket` and the pin from
  `Settings.llm_expected_policy_identity`.
- **Fail closed (§9.2.3)**: every missing piece is collected; on any, the entry prints
  `production composition refuses to start (<role>): missing: <piece>; <piece>…` to stderr and
  exits **2**. Production never degrades to the offline composition.

**Provider qualification gate (§9.2.4) is composition-level, not role-level:** it runs inside
`build_production_world` (and, for the sender, in its production arm) for every *enabled*
provider, before any role dependency is served. All four roles therefore refuse an enabled
provider without a current row; the scheduler's "DB + head only" rule (§2 row scheduler) is
about *role dependencies* — it never overrides the provider gate.

## 3. `build_production_world`

**Home: new module `S/pipeline/production.py`** (world.py's territory; `build_pipeline_world`
stays byte-untouched). Signature:

```python
build_production_world(settings, db, *, clock=None, ids=None) -> ProductionWorld
```

- **Contents (the durable services the four roles share over the real database):** the
  filesystem object store (`settings.object_store_root`, required — a missing root is a role
  dependency failure, checked by the entry before this call); `SystemClock`/`UuidIds` defaults;
  `JobService`, `IdempotencyService`, `BudgetService`, `AuthService`; `ReviewService` with
  `not_configured_release_conditions` and **no** identity-lock hook (the fail-closed defaults
  `api/compose.build_services` documents — Gate 2 blocks until T031/T032; the registry
  conditions arrive with F/G, never the mock `_mock_subjects` path); the V3 surfaces
  (`build_v3_decision_service` with **zero** handlers, `TrackService`,
  `build_v3_amendment_service` with zero providers); `PostgresSharedRateLimiter`;
  `build_workers_janitor`; `build_analytics_service`; the real `LlmReconciler` over
  `LlmGatewayClient(settings.llm_gateway_socket)` (never a fake; with the legacy route it
  simply finds no `llm.subscription` operations); and a `Services` value built exactly like
  `api/compose.build_services` for the serve app.
- **The qualification gate** runs at the end of the build (§5) and refuses the world.
- **Absent, and said so:** `ProductionWorld.absent_capabilities` names what has no production
  form in this tree — research/story/script-maker/intake (fake-backed legacy LLM path),
  references image/voice generation, rendering (comfy/router/leases/gpu-janitor), publishing
  adapters, community, the A5 poll's test-only surfaces. Accessing them is an
  `AttributeError` by construction (the dataclass has no such fields) — absent, never faked.
  The production worker's handler map is therefore **empty in A6c** (C/D/F register handlers
  later); the runtime serves no job type and every claimed job refuses exactly as an
  undeclared handler does today.
- **Refusals (phase-A §2.7, A-T2's clause):** `build_production_world` accepts no factory, no
  test handler, no truth registry — no such parameter exists. The worker entry additionally
  **refuses loudly** when `MICRODRAMA_TEST_WORKER_WORLD` is set while
  `--composition production`: exit 2 naming the seam (the docstring's promise at
  `S/api/worker.py:46-51` becomes an enforced check).
- **The scheduler in production** composes `TriggerScheduler(world, default_catalog())` and
  fires `now=SystemClock().now()` (the production world has no `fakes`; `fire(now=…)` is
  A6b's injection seam used with the wall clock) restricted to the **durable trigger set**
  `PRODUCTION_TRIGGERS = default ids − {w05-render-dispatch, w05-render-poll,
  w12-gpu-janitor}` (render/GPU-provider-bound; absent until D). The registry itself is
  untouched; the selection is the composition's and G/D extend it.

## 4. Enabled providers, configuration identity

Exactly two providers have production forms in this tree; both are gated by their own effect
switches and gain the qualification requirement (§9.2.4: required **together with** the
existing gates — A0's `require_effect`/route/gateway gate and A6a's Settings validator stay
untouched and run first):

| Provider name | Enabled iff (A6c definition) | `configuration_hash` = sha256 over canonical JSON of |
|---|---|---|
| `llm-gateway` | `effect_allowed(PAID_REQUEST)` **and** `llm_route == "subscription"` (A0 §5.7 conditions 1–2; health is the worker role check) | `{"llm_route", "llm_gateway_socket", "llm_expected_policy_identity"}` |
| `telegram` | `notification_transport == "telegram"` (the A6a validator already requires the PUBLIC_ACTION effect) | `{"notification_transport", "notification_token_path", "notification_chat_id_path"}` |

Paths hash, never file contents; the loader's never-log discipline (A6a §7) is unchanged.
Everything else is not enabled (no production form) — no row demanded, the provider merely
absent from the composition. With zero rows in `provider_qualifications`, nothing paid is
enabled: the correct skeleton state.

## 5. The qualification reader and its enforcement

**Reader** (`qualification_status(db, provider, configuration_hash, *, now)` in
`S/pipeline/production.py`): identity = `(provider, configuration_hash)`; the identity's
qualification row is the one with the greatest `(qualified_at, id)` — **supersession by
insertion** (a re-qualification inserts; rows are never updated). Status:

- `current` — that row exists and `qualified_at <= now < expires_at`;
- `expired` — the row exists but `now >= expires_at` (refused exactly like missing, A-T15);
- `missing` — no row for the identity (a wrong configuration hash *is* a different identity:
  refused as missing).

Plain parameterised SQL, an injected aware `now` (never SQL `now()` — A6b N6-8 discipline), a
readonly transaction, **lock-free** (LOCK-ORDER v1.3 §2: composition checks run before any
transaction that takes ranked locks; no new lock family — factmap §6 A6c row).

**Enforcement points:**

1. **Startup** (fail closed, §2): every enabled provider without a `current` row refuses the
   composition with the named piece — `provider llm-gateway: qualification expired`
   (or `missing`), same exit-2 list as every other dependency.
2. **Dispatch (defense in depth — the shape G §3.1 generalises):**
   - worker: `build_production_world` wires `dispatch_admission` (the A3 D-7 pre-dispatch
     gate, `workers/runtime.py:150`) to re-check each enabled provider's currency at every
     admission; a non-current row defers the job (`BUDGET_DEFERRED`) with the provider named
     in the blockers — the job never runs. (Only expiry can drift after startup: identity is
     frozen per process because `Settings` is immutable.)
   - sender: the production arm wraps the transport in `QualifiedTransport` (defined in
     `S/pipeline/production.py`; `notifications/transport.py` untouched) — each send first
     re-checks the enabled provider's row and refuses the attempt (raises, nothing sent) when
     not current.

A0's dispatch-time checks stay untouched (`llm/step.py` is not edited).

## 6. Migration 0060 — `provider_qualifications` (A6c-1)

One append-only table, guarded per the M/0017 pattern (`M/0040`/`M/0050` are the freshest
models). Columns per phase-A §9.2.4 exactly, plus id/schema_version:

```sql
CREATE TABLE provider_qualifications (
  id                 uuid PRIMARY KEY,
  schema_version     text NOT NULL DEFAULT '1.0',
  provider           text NOT NULL CHECK (provider ~ '^[a-z][a-z0-9_.\-]{1,60}$'),
  configuration_hash text NOT NULL CHECK (configuration_hash ~ '^[0-9a-f]{64}$'),
  evidence_ref       text NOT NULL CHECK (length(evidence_ref) BETWEEN 1 AND 200),
  qualified_at       timestamptz NOT NULL,
  expires_at         timestamptz NOT NULL,
  CHECK (expires_at > qualified_at)
);
CREATE TRIGGER provider_qualifications_identity_immutable BEFORE UPDATE ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'id','provider','configuration_hash','evidence_ref','qualified_at','expires_at');
CREATE TRIGGER provider_qualifications_no_delete BEFORE DELETE ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER provider_qualifications_no_truncate BEFORE TRUNCATE ON provider_qualifications
  FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER provider_qualifications_integer_numbers BEFORE INSERT OR UPDATE
  ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers();
CREATE INDEX provider_qualifications_identity
  ON provider_qualifications (provider, configuration_hash, qualified_at DESC);
```

Nothing is mutable (a qualification is a fact; re-qualification inserts). Shared registries:
`EXPECTED_TABLES` + the 9 version-head sites in `X/integration/persistence/test_migrations.py`
gain their rows (every site: `"0050"` → `"0050", "0060"`).

## 7. The flag/CLI surface per role

| Entry | Flag | No-flag path |
|---|---|---|
| serve | `--composition {offline,production}` (default offline) | byte-identical: `_staging_guard` still refuses non-offline modes (exit 2), staging world, staging app |
| worker | `--composition` (same) | byte-identical: staging guard (exit 2), `MICRODRAMA_TEST_WORKER_WORLD` honoured only here (under OFFLINE_MOCK) |
| scheduler | `--composition` (argparse replaces `del argv`) | byte-identical behaviour: one-shot, offline world build, `fire()` contract unchanged |
| sender | already has `--composition` (A6a) | unchanged; the `production` arm replaces the `NotAvailable` hook |

The production arms: role checks (§2) → `build_production_world` → the role's loop. Serve's
production app is `build_components(Services-from-the-production-world)` plus the readiness
probe (§8). Worker's production runtime: empty handler map, the durable limiter, the
qualification `dispatch_admission`; the staging loop body (cycles, janitor, `--once` report)
is shared. The scheduler's production arm fires §3's durable set. The sender's production arm
(§5) keeps `notifications/__main__.py` minimal (the overlap file — every line listed in the
report).

## 8. Serve readiness (A6b OQ-2; phase-A §9.2.2's split)

- **Settings** gains the composition parameters: `scheduler_health_interval_s: int = 60`
  (≥1; A6b §6's "carried into Settings when A6c lands"), plus the gateway parameters
  `llm_gateway_socket` / `llm_expected_policy_identity` (these two landed in P2 — drift log
  v1.1 — because the gateway's configuration-hash identity needs them); env names
  `MICRODRAMA_SCHEDULER_HEALTH_INTERVAL_S`, `MICRODRAMA_LLM_GATEWAY_SOCKET`,
  `MICRODRAMA_LLM_EXPECTED_POLICY_IDENTITY`.
- **Readiness reports scheduler freshness in production and never blocks on it in staging:**
  `AppComponents` gains `scheduler_probe: ReadinessProbe | None = None` and `ReadinessView`
  gains `scheduler: ComponentState = ComponentState.NOT_CONFIGURED` (additive, defaulted —
  every V1 construction stays valid). `is_ready` additionally requires the scheduler state is
  not `UNAVAILABLE`: **not wired (staging/offline) ⇒ `NOT_CONFIGURED` ⇒ never blocks**; wired
  (production only) ⇒ `health(now, interval_s).healthy` ⇒ `OK`/`UNAVAILABLE`. The probe calls
  A6b's `scheduling/metrics.health` with `SystemClock().now()` and the Settings interval.
- Contract cost: `ReadinessView`'s generated schema changes → regenerate committed contracts
  and bump `CONTRACT_VERSION` 2.18.0 → 2.19.0 (`ReadinessView` sits in SUPPORTING_PAYLOADS;
  the CORE pin 75 is untouched). Recorded as a shared-registry row for the cards→A6c merge.

## 9. `make v3-pilot` (A-T17)

**Runner: `S/pipeline/v3_pilot.py`** (demo.py's shape; `S/testing/worker_children.py`'s
test-handler pattern). Target: `make v3-pilot` → `python -m microdrama.pipeline.v3_pilot`,
output `out/v3-pilot/`. The runner **refuses non-offline Settings** (constructs
`OFFLINE_MOCK` itself and exits 2 if the environment forces a paid/public/cloud flag), and
the target's env is the offline set. One reproducible run:

1. `EphemeralPostgres` + `migrate` + the **staging** pipeline world (offline fakes are the
   honest pilot boundary — this is not the production composition).
2. Owner + `create_v3_season` (the real A2 command, human principal).
3. `open_gate(STORY_LOCK)` + a **registered test handler** (`GateHandlerRegistry(for_testing=
   True)` — the A1 injection the production world refuses) deciding APPROVE through the real
   `V3DecisionService.decide` transaction; the handler drives `create_v3_episodes` (the
   tx-level STORY LOCK helper).
4. Test jobs (A-T8/A-T18 types via `install_test_job_types`) enqueued for the season scope
   and **drained by real worker subprocesses** (`_boot` pattern: the real CLI with
   `MICRODRAMA_TEST_WORKER_WORLD=microdrama.testing.worker_children:factory`).
5. The A6b scheduler fires once (`python -m microdrama.scheduling`, no flag) — the
   `v3-daily-summary` calendar claim included.
6. The A6a outbox dispatches (`OutboxDispatcher` with the bot handler registered) →
   `notification_intents` → one sender tick (offline, **fake** transport) → deliveries.
7. The A5 shell: the composed app serves Home + the season progress routes (owner session);
   the pilot records their render outcomes.
8. `out/v3-pilot/run-report.json`: every stage, the gates, the jobs drained, the deliveries,
   an explicit `mock_run: true` and `network_effects` zeros. `runbooks/pilot.md` gains the v3
   section with the honesty table (proven offline vs not claimed).

Test: `X/integration/v3/test_v3_pilot.py` runs the scenario through the real composed app
(supprocesses for the worker/scheduler legs), offline env.

## 10. Drift log

- v1.0 (21 Nov, pre-P1): anchors verified at `d62705e` — serve `_staging_guard` :36,
  `_build_world` :48; worker `_world` :46 (seam under OFFLINE_MOCK only), guard :129;
  scheduling `del argv` :23, offline build :40; notifications `build_sender` :24, production
  arm :33-39, credential pre-check :76; world `build_pipeline_world` :394;
  migrate `applied` :72 / `migrate` :80; step `require_llm_route` :630 (gate at dispatch
  :948); metrics `health` :163; config Settings :43 / `require_effect` :115;
  worker_children `factory` :529; Makefile `check` :56 / `pilot` :62. No drift found.
- v1.1 (21 Nov, P2): the gateway Settings parameters (`llm_gateway_socket`,
  `llm_expected_policy_identity`) moved from P5 into P2 — the gateway configuration-hash
  identity (§4) needs the fields the moment the gate exists. P5 keeps only
  `scheduler_health_interval_s` and the readiness wiring. Recorded as a deviation in the
  build report.
- v1.1 (21 Nov, P1): the integer-numbers guard on 0060 is installed per the M/0017 pattern
  but is **vacuously satisfied** — the table has no numeric or jsonb column, so no violating
  input exists; the A-T16 test proves the trigger's installation (and every other guard by
  violation). The brief's "every guard fires (… integer-only)" is met to the extent the
  schema allows; recorded as a deviation in the build report.
- v1.2 (21 Nov, P3): **the production composition wires a queue readiness probe** (over the
  durable jobs table — the queue IS the database). Staging wires none (today's shape:
  `build_components` never set `queue_probe`, so staging /ready reports not-ready on the
  queue component — unchanged). Without this, production /ready could never report ready;
  `api/compose.build_components` gained an optional `queue_probe` parameter (default None,
  staging byte-identical). Also: `build_production_world` refuses the subscription route
  without the paid effect (mirroring `build_pipeline_world`'s A0 §5.5(6) check), and serve's
  `--composition production` applies to the `serve` command only (`create-owner` stays the
  staging bootstrap tool — a production owner bootstrap is G's activation checklist).
- v1.3 (21 Nov, P4): `build_production_world` gains `with_store=False` for the scheduler —
  spec §9.2.2's "the object store is a serve/worker dependency" made literal: the
  scheduler's world has no store and no review service. The sender entry now honours
  `MICRODRAMA_SKIP_MIGRATE` exactly as serve/worker do (unset = today's behaviour), so the
  arm's head check is reachable through the real CLI. A6a's `test_a6a_at13.py` pin of the
  pre-A6c `NotAvailable` hook was updated to assert the wiring (shared-test edit).
- v1.3 (21 Nov, P6): the pilot seeds the planning track to `PLANNED` before the STORY LOCK
  gate (A1 ships no plain planning edges — `AVAILABLE_PLANNING_EDGES` is empty; the
  A1/A2 tests' own pattern); the gate edge (the DECIDED event) performs the real
  PLANNED → STORY_LOCKED hop. The scheduler's `summary.daily` emission is the pilot's real
  bot event (phase A has no other bot-event emitter in the tree).

## 11. Test plan (A-T15..A-T17 mapping)

| Clause | File::case |
|---|---|
| A-T15 each role fails closed per dependency (serve, worker) | `test_production_composition.py` serve/worker cases (subprocess `_boot` copy) |
| A-T15 each role fails closed (scheduler, sender) | `test_production_composition.py` scheduler/sender cases |
| A-T15 expired qualification refused | `test_production_composition.py` qualification cases (startup + dispatch) |
| A-T15 the scheduler starts without its own health | `test_production_composition.py` cold-boot case |
| A-T15 staging is unchanged | `test_production_composition.py` no-flag cases + `test_serve_entries.py` extended |
| A-T16 0060 on a populated V1 database, guards, catalog | `test_migrations.py::test_a6c_0060_provider_qualifications_upgrade` (+ catalog auto) |
| A-T17 `make v3-pilot` shell end to end, test handlers | `test_v3_pilot.py` + the target invoked once offline |
| P5 readiness/config | `test_production_composition.py` readiness cases + `test_config.py` extended |

Red lines per package via WIP scratch commits (`wip/a6c-p<N>-red`), node ids recorded in the
build report.

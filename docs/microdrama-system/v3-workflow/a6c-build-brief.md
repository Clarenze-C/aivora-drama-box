# A6c build (GLM): production compositions (all roles), qualifications, the final shell pilot

Orchestrator: Opus, 21 Nov 2026 (GLM weekend driver).
- **Base:** the v3-integrate head, in a fresh worktree the launcher created for you. **HEAD is
  the head the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the
  report's first content line. (At brief time that head was `d62705e` on `feat/v3-integrate` —
  A4 `a04b62c` + merges A5 `d9c129d` → A6a `ba8de79` → A6b `f278b70` + the integrate fix, per
  `v3-integrate-REPORT.md`; if your `git rev-parse HEAD` differs, the launcher's head wins —
  record it, do not "fix" it.)
- **"With the diff" — you write the note.** A6c has no pre-written, critiqued design note and
  **no separate critique step**: your first package (P0) is `A6c-design-note.md`, written in the
  **main checkout's** `v3-workflow/` **before any code**, and kept current as the build reveals
  drift (update it before every commit; the orchestrator commits it). The note is the build's
  authority once written: pin every schema, flag, dependency list and test file there, cite
  phase-A §9.2 and LOCK-ORDER v1.3 ranks by number, and never restate them. If anything in the
  spec proves impossible against the code, stop at a red test and record a finding — never
  redesign phase A, never weaken an acceptance test.
- **Risk:** this package wires the entry points a real deployment would run. Production
  composition must **fail closed** everywhere: a missing dependency, an unqualified or expired
  provider, a test-handler injection into a production world — each refuses, never degrades to
  offline. The offline/staging default must stay **byte-identical** where any V1 path can see
  it.
- **Scope: A6c only.** The sibling `v3-cards` chain fixes review cards on its own branch from
  the same head, touching `review/v3_ui.py`, `review/v3_progress.py`,
  `notifications/{sender,messages,transport,__main__}.py`, `contracts/v3.py`,
  `core/v3_amendments.py` and `tests/integration/v3/test_runtime_lanes.py`. **Avoid those files
  where you can; never build their parts.** One of them — `notifications/__main__.py` — holds
  A6a's explicit A6c hook and **must** be edited: keep the diff there minimal and list every
  line under "Shared-registry edits". The later merge order is **cards → A6c** onto `d62705e`.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` =
`microdrama/tests/` (read code by range: grep the symbol, then Read the lines).

1. **`phase-A-spec.md`**: §10's A6c row ("Production compositions (all roles), qualifications,
   final shell pilot"; "With the diff"); §11's **A-T15, A-T16, A-T17**; **§9.2 in full**
   (production composition, AC-21: selection on serve/worker/scheduler/sender, role-specific
   startup dependencies, fail closed, `provider_qualifications`, A0's dispatch-time checks
   stay, staging separate and unchanged); §9.1 items 3–5 (the definitions the readiness and
   pilot consume); §2.7 (`build_production_world` **refuses test-world injection** — the A-T2
   clause "production refuses test handlers"); §1 (V1 preserved by enforcement); §6 (lock
   order — the ranks the note's audit speaks in).
2. **`phase-A0-spec.md` §5.7** (the composition gate: `require_effect` flag +
   `MICRODRAMA_LLM_ROUTE=subscription` + gateway health with the expected policy identity;
   "the production entry point is phase A's `build_production_world`"; the staging worker's
   OFFLINE_MOCK guard stays) and **§7** (live qualification — A6c builds the *table and its
   enforcement*, never the qualification *procedure*: no live call, ever).
3. **`phase-G-spec.md` §0 and §3.1** — the boundary. G completes A6c's skeleton **in place**:
   per-provider completion checks at startup and dispatch, the default-off per-provider
   switches, CPU-quota deployment units, `ProductionCompositionV3`, the activation checklist.
   **A6c builds none of that.** A6c ships: role selection, role-specific startup dependencies,
   fail-closed exits, `provider_qualifications` with expiry enforcement, staging unchanged.
4. **`SPEC-v3.md`**: §1 (hard rules: offline-first, paid effects gated); §10.6 (the production
   composition; "Phase G completes and qualifies this composition (A builds the skeleton)");
   §10's phase table row A.
5. **`LOCK-ORDER.md` v1.3** — normative ranks; `lock-factmap.md` §6's A6c row: **"no new locks
   declared; composes the packages above and inherits their orders"**. Cite ranks; do not edit
   the file (below).
6. **`A6b-design-note.md` §6** (health: last `SUCCEEDED` tick within 3 × the interval, skips
   confer nothing; OQ-2 — the interval is "carried into `Settings` when A6c lands"; "serve
   readiness (A6c) and the summary consume it"; "the scheduler itself **never** depends on
   scheduler freshness") and **`A6a-design-note.md` §6** (`build_sender(settings, db, *,
   composition="offline")`; `"production"` → `NotAvailable` "until A6c wires it (the explicit
   hook A6c replaces)"; the telegram credential pre-check).
7. **What A6c composes** (the merged tree you build on): `v3-integrate-REPORT.md` (the
   shared-registry reconciliation table — what the merged `contracts/v3.py`,
   `test_migrations.py`, `core/events.py` and scheduling registry now carry), plus
   `a4-build-REPORT.md` (the amendment services your production world must compose),
   `a5-build-REPORT.md` (the UI shell routers in `api/compose.py`; the poll),
   `a6a-build-REPORT.md` (the sender process, the fake transport, the registry inventory),
   `a6b-build-REPORT.md` (the `fire()` contract, `scheduling/__main__.py` unchanged — "the
   offline world build, one-shot, `only=`/signature preserved; production composition is A6c";
   `SCHEDULER_LOCK_KEY`, metrics/health).
8. **`DECISIONS.md`** has no A6c-specific ruling; the one that touches your surface: the bot
   chat-ID file lives at `/root/.secrets/drama-box/dramabox-bot.chat_id` (A6a finding 2) —
   never print it, never point Settings at a new path.
9. The code surface at **your** HEAD (anchors verified at `d62705e`; re-anchor by symbol before
   editing and record drift): `S/api/serve.py` (`_staging_guard` ~:30, `_build_world` ~:43,
   `_build_app` ~:57), `S/api/worker.py` (`_world` ~:46 with the `MICRODRAMA_TEST_WORKER_WORLD`
   seam honoured only under OFFLINE_MOCK; the A3 `--queues`/`--name` flags), `S/scheduling/
   __main__.py` (`del argv` ~:29; the unconditional offline world build ~:40, the docstring's
   deployment contract), `S/notifications/__main__.py` (`build_sender` ~:27, the production
   `NotAvailable` ~:43, the credential pre-check ~:61), `S/pipeline/world.py`
   (`build_pipeline_world` ~:394 — "OFFLINE_MOCK only"; `build_fake_providers`;
   `FilesystemObjectStore` on `settings.object_store_root`), `S/persistence/migrate.py`
   (`applied` ~:72, `migrate` ~:80 — checksums, `target=`), `S/llm/step.py` (`GatewayUnhealthy`
   ~:89; the composition gate ~:638), `S/scheduling/metrics.py` (`health(now, interval_s)`),
   `S/config.py` (Settings ~:48: execution mode, the three effect flags, `llm_route`,
   `object_store_root`; `require_effect` ~:115), `S/core/registry/policy.py` (the
   rights/capability/preset registry vocabulary your qualification check composes with),
   `S/testing/worker_children.py:529` `factory` (the test-world seam contract), `Makefile`
   (`check` :56, `pilot` :62), `runbooks/pilot.md` (the V1 pilot's shape and honesty table —
   the v3 pilot runbook section follows it), and the tests `X/unit/api/test_serve_entries.py`,
   `X/unit/api/test_composition.py`, `X/unit/scaffold/test_config.py`,
   `X/integration/persistence/test_migrations.py` + `test_schema_catalog.py`,
   `X/integration/v3/test_runtime_lanes.py` (**v3-cards' file — the subprocess `_boot` pattern
   to copy, never the file to edit**), `X/conftest.py`.

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase A.

## What A6c is (and is not)

- A6c wires the **four role entry points** — serve (`S/api/serve.py`), worker (`S/api/worker.py`),
  scheduler (`S/scheduling/__main__.py`), sender (`S/notifications/__main__.py`) — with
  `--composition` selection: `offline` (the default, staging — **byte-identical behaviour to
  today when the flag is absent**) and `production`. `scheduling/__main__.py` "no longer always
  builds the offline world for production" (§9.2.1); serve keeps its staging guard for the
  staging composition and gains the production path beside it.
- **`build_production_world`** (phase-A §2.7, A0 §5.7) — the production composition entry point
  in `S/pipeline/world.py`'s territory (the note pins the exact home): the durable services the
  four roles share over the real database, **no fake-provider world**, no test-handler
  injection (the seam is refused exactly as `S/api/worker.py`'s docstring already promises),
  and no provider enabled without a current qualification. What phase A has no production form
  of yet (V3 production selectors do not exist; adapters are C/D/F) is simply **absent**, and
  the composition says so — never faked.
- **Startup dependencies are role-specific** (§9.2.2), each checked before serving/claiming/
  firing/sending, failing closed with exit ≠ 0 **and the named list** (§9.2.3): DB reachable +
  migrations at the expected head (all four roles; "expected head" = the discovered migration
  head of the running code, per `S/persistence/migrate.py`); the object store (serve, worker);
  the gateway (worker, only if `LlmStep` is enabled — A0 §5.7's gate); **scheduler freshness is
  serve-readiness only and never a dependency of the scheduler itself**.
- **`provider_qualifications`** (§9.2.4; migration 0060): provider, configuration hash,
  evidence ref, `qualified_at`, `expires_at` — **required, together with the existing
  capability/rights/preset gates, for every enabled provider**; an **expired** qualification is
  refused exactly like a missing one (A-T15). A0's dispatch-time checks stay untouched. With no
  rows, nothing paid is enabled — that is the correct skeleton state (phase-G §0: "A6c's
  skeleton with no qualified providers").
- **Staging is a separate composition** (§9.2.6): its guards and defaults are unchanged —
  serve's `_staging_guard`, the OFFLINE_MOCK effect refusals, the fake transports all stay
  byte-identical in behaviour.
- A6c is **not**: per-provider live switches or the startup-vs-dispatch completion matrix,
  CPU-quota units, `ProductionCompositionV3`, the qualification *procedure* or any live call
  (all phase G / A0 §7); any adapter, selector or pipeline machinery (C/D/F); UI changes (A5);
  scheduler behaviour (A6b — you only add the composition selection around its `fire()`);
  outbox/sender behaviour (A6a — you only replace the `build_sender` hook); any change to V1
  selection, V1 timing, V1 job keys, or any applied migration byte.

## Packages (commit each one; never amend)

A-T15..A-T17's clauses map to packages as marked. Test files are named here; the note (P0) pins
the exact cases inside them, and any split or rename the note makes is recorded as a deviation.

- **P0: `A6c-design-note.md` — the design, before any code.** In the main checkout's
  `v3-workflow/`, **not committed by you**. Sections the note must carry: the composition
  matrix (role × dependency × failure mode); `build_production_world`'s exact contents and its
  refusals; the 0060 DDL and guards; the qualification reader's semantics (identity = provider
  + configuration hash; currency = `qualified_at ≤ now < expires_at`; the composition with the
  capability/rights/preset gates and A0's gate); the flag/CLI surface per role; the readiness
  contract; the `v3-pilot` scenario and its report shape; the lock audit (expected: no new
  rows); the test plan mapped to A-T15..A-T17. Keep it current as drift is found.
- **P1: migration `0060_v3_provider_qualifications.sql` + catalog.** The note's DDL: one
  append-only table, guarded per the `M/0017` pattern (immutable identity columns, no
  DELETE/TRUNCATE, integer-only numbers, supersession by insertion never by update — the note
  pins the exact guard set; `M/0040`/`M/0050` are the freshest models). `EXPECTED_TABLES` and
  the version-head lists in `X/integration/persistence/test_migrations.py` gain their rows
  (every one of the 9 sites the A6b report inventoried). Tests:
  `X/integration/persistence/test_migrations.py::test_a6c_0060_provider_qualifications_upgrade`
  — **A-T16**: seed a populated **V1** database (the A1 pattern: V1 seasons/episodes/approvals/
  jobs seeded at the V1 acceptance point via `S/testing/seed.py`), migrate to head, compare
  every existing row, assert applied checksums unchanged, every guard fires (TRUNCATE, DELETE,
  identity-immutable, integer-only), `EXPECTED_TABLES` superset holds; the catalog tests then
  cover the table automatically.
- **P2: the qualification gate.** The reader (`expired`/`missing`/`current` per provider +
  configuration hash) and its enforcement points: composition startup (an **enabled** provider
  without a current row refuses startup, naming provider and missing piece) and the dispatch
  seam (an enabled provider whose row **expired after startup** is refused at dispatch —
  defense in depth, the same shape G §3.1 later generalises). Composes with — never replaces —
  the existing capability/rights/preset gates and A0's `require_effect`/route/gateway gate.
  Tests: `X/integration/v3/test_production_composition.py` (new file; the qualification cases:
  current row passes, missing refused, **expired refused**, wrong configuration hash refused,
  unenabled provider merely disabled). **A-T15 clause "expired qualification refused".**
- **P3: `build_production_world` + the serve and worker roles.** The production world (no
  fakes, no test seam — a test-world injection attempt into it is refused loudly);
  `--composition` on `S/api/serve.py` and `S/api/worker.py`; the role checks: DB + migrations
  at the expected head, the object store (both), the gateway (worker, only when `LlmStep` is
  enabled); fail-closed exit ≠ 0 **with the list**. Tests: the serve/worker cases of
  `test_production_composition.py` (subprocess boots on the `test_runtime_lanes.py` `_boot`
  pattern — copied, never edited: each missing dependency fails closed naming the piece; the
  list is the error; the test seam is refused; **staging unchanged** — no-flag invocations
  byte-identical, `_staging_guard` still refuses non-offline staging) +
  `X/unit/api/test_serve_entries.py` extended for the new flags' parsing and defaults.
  **A-T15 clause "each production role fails closed per dependency" (serve, worker half) +
  "staging is unchanged" (serve half).**
- **P4: the scheduler and sender roles.** `S/scheduling/__main__.py` gains `--composition`
  (argparse; the no-flag path keeps today's bytes and behaviour — one-shot, offline world,
  `only=` support if the note keeps it); `production` builds the production world with **only**
  the DB + migrations-head check — **the scheduler starts without its own health** (no
  scheduler_ticks row, stale ticks, or absent metrics can refuse its startup; the loneliest
  cold boot still fires). `S/notifications/__main__.py`: `build_sender`'s `production` arm
  replaces A6a's `NotAvailable` — the qualified production composition (DB + migrations head;
  credentials per the existing pre-check; no object store, no gateway, no scheduler
  dependency), **minimal diff, every line listed under "Shared-registry edits"**. Tests: the
  scheduler/sender cases of `test_production_composition.py` (cold-boot-without-health fires;
  each role's missing DB/head fails closed; the production sender wiring with the **fake**
  transport under offline env — no credential read, no network). **A-T15 clauses "each
  production role fails closed per dependency" (scheduler, sender half), "the scheduler starts
  without its own health", "staging is unchanged" (both entry points' no-flag paths).**
- **P5: serve readiness + the Settings interval (A6b OQ-2).** The health interval (default
  60 s) and the composition parameters it belongs with land in `Settings`
  (`X/unit/scaffold/test_config.py` extended); serve's **readiness** consumes A6b's
  `health(now, interval_s)` — readiness reports scheduler freshness in production and never
  blocks on it in staging; the scheduler-side negative (P4) and the serve-side positive are
  two ends of §9.2.2's rule. Tests: the readiness cases of `test_production_composition.py` +
  the config unit tests. (Completes A-T15's dependency matrix.)
- **P6: `make v3-pilot`.** A Makefile target + runner module (the note pins the module's home;
  `S/pipeline/demo.py` is the V1 shape to follow, `S/testing/worker_children.py` the
  test-handler pattern): one reproducible offline run of the **V3 shell end to end with test
  handlers** — V3 season created through the real A2 commands, gates activated and decided
  through the real A1 transaction, episodes and jobs drained by real workers with **test**
  handlers installed (never production handlers, never fakes-of-fakes), the A6b scheduler
  firing, events fanning out through the A6a outbox to the fake transport, and the A5 shell
  rendering progress/Home at the end. Output lands under `out/v3-pilot/` with a run report
  (every stage, the gates, the deliveries, an explicit `mock_run: true` label — the honesty
  table of `runbooks/pilot.md` gets a v3 section). **Offline/mock only: no paid call, no cloud
  resource, no public action — the runner itself refuses any non-offline Settings, and so does
  the target's env.** Tests: `X/integration/v3/test_v3_pilot.py` (new; the scenario through the
  real composed app) + the target invoked as `make v3-pilot` at least once in the package's
  green line (offline env). **A-T17 clause "`make v3-pilot` runs the shell end to end with test
  handlers".**
- **P7: A-T15..A-T17 end to end + V1-unchanged sweep.** One named test per remaining clause
  (the file/case table in the note), including the A-T16 re-proof at head (the P1 upgrade test
  green on the final tree) and the full pilot run through the target. The V1-unchanged proofs:
  the no-flag entry points byte-identical (serve, worker, scheduler, sender — assertion by
  behaviour, not bytes, where the files changed), `X/unit/api/test_serve_entries.py` +
  `X/unit/api/test_composition.py` green unedited where possible (any edit is a listed
  shared-registry row), `make check` + V1 `make pilot` stay the orchestrator's gate — you prove
  the suites, not the gate. **A-T15..A-T17, each clause named in the report's mapping table.**

**Not in A6c:** everything in the "is not" list above, plus: no edit to `LOCK-ORDER.md`, no new
advisory lock, no new queue lane or job type, no new `DeferReason`/`GateType`, no contract
payload (avoid `contracts/v3.py` — v3-cards owns it this round), no deployment or systemd
units, no live anything.

## Migrations

**This package owns numbers 0060–0069 only.** (A5 owns 0037–0039, A6a 0040–0049, A6b 0050–0059;
none of those gaps exist on your branch.) Re-audit at your HEAD
(`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`; at `d62705e` the tail
is `0036_v3_amendments.sql, 0040_v3_notifications.sql, 0050_v3_scheduler_periods.sql`) and
record the tail in the report. Plan for exactly one: `0060_v3_provider_qualifications.sql`
(the note's A6c-1; numeric filename resolved at build time). **Applied migration bytes are
never edited** — 0001–0050 are untouchable. A second migration (0061+) only if the note forces
it, and the report explains why.

## Parallel sibling and shared registries

`v3-cards` (`dramabox-v3-cards`, `.scratch/v3-cards`, `feat/v3-cards` from the same head `d62705e`)
builds at the same time; the later merge order is **cards → A6c** onto `d62705e`. Therefore:

- **Its files:** `review/v3_ui.py`, `review/v3_progress.py`,
  `notifications/{sender,messages,transport,__main__}.py`, `contracts/v3.py`,
  `core/v3_amendments.py`, `tests/integration/v3/test_runtime_lanes.py`. Avoid them where you
  can — your role tests go in **new** files (`test_production_composition.py`,
  `test_v3_pilot.py`), your subprocess-boot helper is a **copy** of the lanes pattern, and the
  `notifications/__main__.py` edit is the one unavoidable overlap: keep it to the `build_sender`
  production arm + whatever flag plumbing that file itself needs, and list **every** line of it
  under "Shared-registry edits".
- **Every edit to a shared registry or shared test file goes in the report under
  "Shared-registry edits"**, file + the exact rows/lines. The known ones: `EXPECTED_TABLES`
  and the 9 version-head sites in `X/integration/persistence/test_migrations.py`;
  `X/unit/api/test_serve_entries.py` and `X/unit/scaffold/test_config.py` (extended, not
  rewritten); the `Makefile` (`v3-pilot` + its help line); `S/config.py`; the four entry
  points and `S/pipeline/world.py` (yours — listed for completeness).
- **LOCK-ORDER v1.4 proposals, not edits:** do **not** edit `LOCK-ORDER.md` (v1.4 is being
  drafted in parallel). The factmap's A6c row expects **no new locks** — qualification reads
  are lock-free, the composition checks run before any transaction. The report carries a
  "LOCK-ORDER v1.4 proposals" section even if it says "none": if any A6c transaction cannot be
  expressed in v1.3 ranks, that is a red test + finding, not a registry hack.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a6c-prod`, branch `feat/a6c-prod`, created by the
launcher from the v3-integrate head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits
  (`wip/a6c-p<N>-red`), restored onto the build branch.
- **Resume:** write `a6c-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/` (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-build-REPORT.md`);
  you do not commit it, and you do not commit `A6c-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit
  on a scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests (the new tests plus the test files of the code you
  touched — for entry-point changes that includes `X/unit/api/test_serve_entries.py` and, when
  you touch the scheduler entry, `X/integration/pipeline/test_scheduler_driven_path.py`).
  After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can
  run ~an hour; keep each command under 10 minutes; split by file if one directory still
  exceeds it), then `tests/integration/pipeline`, then `tests/integration/v3`, then
  `tests/contract`, then `make lint`. Each command under 10 minutes (split further if needed).
  Do not run the full `make check` or V1 `make pilot`; the orchestrator runs the gate — but
  `make v3-pilot` **is yours**: run it once, offline, in the final sweep.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under
  the network guard). The offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK
  MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
  MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/a6c-basetemp`. No interactive pytest flags. `make lint` before
  every commit (unmasked — never `make lint | tail`). Subprocess boot tests run under the same
  CPUQuota scope.
- **Offline only. No paid call, no cloud resource, no public action — in code, tests and the
  pilot alike.** No pushes, merges, service restarts or deletions (`rm`). Never print
  environment variables, keys or tokens; never read the bot credential files. No domain or
  deployment actions. `rm` is refused by the chain's safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- the A-T15..A-T17 clause → test mapping (every clause of all three, each naming its file and
  cases);
- **the migration tail re-audit** and the 0060 receipt;
- **Shared-registry edits** (every row, and every line of the `notifications/__main__.py`
  overlap, for the cards → A6c merge);
- **LOCK-ORDER v1.4 proposals** (expected "none" — say so explicitly, or the rows);
- the drift found re-anchoring this brief's line refs;
- deviations; findings (anything A6c needs from A0–A6b, phase G's boundary, or the sibling that
  they lack); pending-ruling items; "Resume here".

Top marker when done (its own line within the report's first 12): `A6c: ALL PACKAGES DONE`.
Final message: one line per package (commit and what it proved), then the final test counts.

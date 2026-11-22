A5: ALL PACKAGES DONE

# A5 build report — the V3 UI shell

**Base SHA (launcher's head, `feat/a5-ui`): `ec6b96ccc08cbfaae3d21970b733da7d1d81bf7f`**
(brief-time head was `e8ceefd`; the launcher's head wins, recorded, not "fixed").

## Status

| Package | What | Commit | Status |
|---|---|---|---|
| P0 | `A5-design-note.md` (docs, not committed by builder) | — | DONE (v1.1) |
| P1 | `TabVector` contracts + `review/v3_progress.py` read model + unit matrix | `dd5154c` | DONE |
| P2 | extended `progress.json` + poll (script, banner) | `d919613` | DONE |
| P3 | Home, Episodes board, header tabs, selected episode | `c31ab45` | DONE |
| P4 | Recovery + waits screens | `0775b4e` | DONE |
| P5 | Costs screen | `1ded1d0` | DONE |
| P6 | Amendment screens (impact + Confirm) | `995e655` | DONE |
| P7 | A-T7 end-to-end + V1-unchanged sweep | `b5ac3de` | DONE |

Migration tail re-audited at HEAD: `0034, 0035, 0036_v3_amendments.sql` — A5 plans zero
migrations.

## Red / green lines

- **P1** red (WIP commit `wip/a5-red-tests`, not on the build branch): collection failed
  at `ImportError: cannot import name 'TabStatus' from 'microdrama.contracts.v3'` —
  the whole `tests/unit/review/test_v3_tab_vector.py` was red before any implementation.
- **P1** green: `tests/unit/review/test_v3_tab_vector.py` — **64 passed**
  (52 matrix rows + 12 standalone) in 75 s; `tests/contract/` 478 passed (no drift);
  `ruff check` + `format --check` clean on the touched files.
- **P2** red (WIP commit `wip/a5-red-tests`): 8/9 of
  `tests/integration/v3/test_ui_progress_endpoint.py` failed (no routes; one
  404-vs-NotFound coincidence noted).
- **P2** green: `tests/integration/v3/test_ui_progress_endpoint.py` **9 passed** +
  `tests/unit/api/test_composition.py` 8 passed (router composition unchanged);
  ruff clean. Deviation: the missing-CSRF-on-unsafe-methods negative lands with the
  form routes that carry it (P4/P6) — this package's endpoint is a GET; all A5 forms
  share the same `human_session` dependency.
- **P3** red (WIP commit `wip/a5-red-tests`): 8/9 of `tests/integration/v3/test_ui_shell.py`
  failed (no board route, no stage notes).
- **P3** green: `tests/integration/v3/test_ui_shell.py` **9 passed** — one page renders
  all seven statuses, the badge exactly when an activation is open, tabs 5–9 scope to
  the selected episode, the board's mini-steppers per episode, V1 proposals page free of
  V3 artifacts; ruff clean.
- **P4** red (WIP commit `wip/a5-red-tests`): 9/11 of `tests/integration/v3/test_ui_recovery.py`
  failed (no recovery/waits routes).
- **P4** green: `tests/integration/v3/test_ui_recovery.py` **11 passed** — candidates with
  classification, season-scoped exclusion, reconcile pass (phase-A arms → honest skipped
  dispositions), resolve RESUME through the real service, foreign-job NotFound with
  nothing written, CSRF negatives, concurrent waits staying together after a resume; ruff
  clean.
- **P5** red (WIP commit `wip/a5-red-tests`): 5/6 of `tests/integration/v3/test_ui_costs.py`
  failed (no costs route).
- **P5** green: `tests/integration/v3/test_ui_costs.py` **6 passed** — the panels render from
  a real A2 ledger (create → setup approval → episodes → holds → settlement), the separate
  quantities each carry their own value, season total vs budget from the forecast, empty
  ledger, service-credential 403, foreign owner 404, and the V1 episode-costs route
  unchanged (owner reading a V1 account through the legacy reader); ruff clean.
- **P6** red (WIP commit `wip/a5-red-tests`): 7/8 of `tests/integration/v3/test_ui_amendments.py`
  failed (no amendment screen routes).
- **P6** green: `tests/integration/v3/test_ui_amendments.py` **8 passed** — impact renders
  cost-first (index-ordered in the HTML), Confirm repeats the shown hash/revision through
  A4's command, the applied amendment is listed, a stale impact is a visible refusal with
  "re-open the impact screen" and no amendment row, NOT_AVAILABLE renders as an
  explanation, service-credential 403, foreign owner 404, missing CSRF refused; ruff clean.
- **P7** red (WIP commit `wip/a5-red-tests`): 14/14 of `tests/integration/v3/test_a5_at7.py`
  failed on the scratch branch (no shell there).
- **P7** green: `tests/integration/v3/test_a5_at7.py` **14 passed** — one named test per
  A-T7 clause (see the mapping below) through the real composed app with real login.

## A-T7 clause → test mapping

| A-T7 clause | Primary proof | Supporting |
|---|---|---|
| typed `TabVector` for every combination | `test_a5_at7.py::test_at7_1_the_endpoint_serves_the_typed_vector` + `test_at7_2_every_status_combination_renders` (7 states × the rendered header) | `test_v3_tab_vector.py` (the 52-row matrix), `test_ui_shell.py::test_every_status_renders_in_the_header` (all seven on one page) |
| selected episode | `test_a5_at7.py::test_at7_3_tabs_5_9_act_on_the_selected_episode` | `test_ui_shell.py::test_tabs_5_9_follow_the_selected_episode`, unit `test_tabs_5_9_follow_the_selected_episode` / `test_no_episodes_pre_story_lock` / `test_cancelled_episode_blocks_its_tabs` / `test_foreign_selected_episode_is_not_found` |
| open vs unopened gates | `test_a5_at7.py::test_at7_4_a_gate_is_open_only_through_an_activation` | unit `test_future_gate_is_never_open_without_an_activation`, `test_decided_and_superseded_activations_are_not_open`; `test_ui_shell.py` badge tests |
| status precedence | `test_a5_at7.py::test_at7_5_conflicting_signals_resolve_by_the_one_rule_order` (two seasons: blocked > gate > quota/running) | unit matrix rows `s3-open-gate-vs-quota`, `s3-blocked-vs-open-gate`, `s3-j-running-vs-open-gate`, `s3-w-reconcile-plus-quota` |
| one primary action per tab | `test_a5_at7.py::test_at7_6_exactly_one_primary_action_per_tab_in_every_driven_state` (every tab probed in two states) | unit `test_every_tab_carries_the_unavailable_marker_in_phase_a` (gate tabs: Decide only while open) |
| unavailable phases | `test_a5_at7.py::test_at7_7_unavailable_phases_show_their_reason` | unit matrix (the marker asserted on every row); `test_ui_shell.py::test_unavailable_tabs_show_a_reason_and_no_enabled_gate_action` |
| polling without overlap, visible recovery | `test_a5_at7.py::test_at7_8_the_poll_never_overlaps_and_recovers_visibly` | `test_ui_progress_endpoint.py` (the script's guard/banner wiring, the endpoint's shape and auth negatives) |

## Route and template inventory as built

Routes (all in `review/v3_ui.py::build_v3_ui_router`, composed in `api/compose.py`;
deviation from note §6: **none** — every planned route exists, none extra):
`GET /ui/v3/progress.js` (static, no data) · `GET /ui/v3/seasons/{sid}/progress.json` ·
`GET /ui/v3/seasons/{sid}` (Home, `?episode=`) · `GET /ui/v3/seasons/{sid}/episodes` ·
`GET|POST /ui/v3/seasons/{sid}/recovery[/reconcile|/resolve]` ·
`GET /ui/v3/seasons/{sid}/waits` · `GET /ui/v3/seasons/{sid}/costs` ·
`GET /ui/v3/seasons/{sid}/amendments` · `POST .../amendments/impact` ·
`POST .../amendments/confirm`.

Templates (all new under `review/templates/`; V1 files byte-untouched):
`v3_base.html` (extends `base.html`: the tabs header, stage notes, switcher, poll,
banner) · `v3_home.html` · `v3_episodes.html` · `v3_recovery.html` · `v3_waits.html` ·
`v3_costs.html` · `v3_amendments.html` · `v3_amendment_impact.html`.

New modules: `contracts/v3.py` (the A5 payload section), `review/v3_progress.py`
(`V3ProgressProjection`), `review/v3_ui.py` (the router). Touched existing:
`api/compose.py` (one router registration + `jobs`/`clock`/`amendments` wiring).

## V1-unchanged proofs

- `git diff --stat ec6b96c..HEAD -- src/microdrama/review/templates/` shows only NEW
  `v3_*.html` files — no V1 template byte changes; `review/api.py`, `review/progress.py`
  and every V1 route are untouched (the diff adds `review/v3_*` modules only).
- The V1 UI suites run unedited in the unit sweep (`tests/unit/review/` — test_ui,
  test_http, test_intake_ui, test_progress among them).
- `test_ui_shell.py::test_the_v1_proposals_page_carries_no_v3_artifacts` and
  `test_ui_costs.py::test_the_v1_episode_costs_route_is_unchanged` assert the V1
  surfaces render without V3 artifacts and keep their shape.

## Deviations

- **P2's "missing CSRF on unsafe methods" negative** moved to P4/P6 with the form routes
  that carry it (`test_reconcile_requires_csrf`, `test_resolve_requires_csrf`,
  `test_confirm_requires_csrf`); the progress endpoint is a GET and all A5 forms share
  the same `human_session` dependency (CSRF enforced there).
- **The matrix is 52 rows** (note §3 v1.1 as built), not the 66 sketched in note v1.0 —
  the note was updated to the as-built count and breakdown before P1's commit.
- `test_a5_at7.py::test_at7_5` proves precedence with TWO seeded seasons instead of
  removing a job (jobs are append-only — a DELETE is refused by the 0030 guard).
- Note §4 says "one readonly transaction": `season_view` does compute in ONE readonly
  transaction, but the screen routes open separate short readonly transactions for their
  scope checks (`_scope_check`) — still lock-free display reads; recorded here.
- **One load flake in the final sweep** (green twice on immediate rerun, pre-existing at
  the A4 base): see "Final test counts" —
  `test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues`.
  Not patched (a patch would change A4's test code); card candidate.

## Findings (A5 needs from A1–A4)

1. **A3's `run_recovery_pass` has no season filter** (`core/v3_recovery.py`): the pass
   walks recovery candidates across **all** seasons, so a season-scoped reconcile button
   (SPEC-v3's operations screens) cannot call it without one season's owner settling
   another season's units. A5's conservative answer as built: the reconcile route first
   checks for foreign pending recovery (`jobs.track IS NOT NULL AND season_id <> this`
   in CANCELLED/NEEDS_RECONCILIATION) and refuses visibly (`NotAvailable`, "another
   season has pending recovery…"). No change was made into A3's code. See
   pending-ruling 1 for the B–G decision.

## Pending-ruling items

1. The reconcile button's cross-season guard (finding 1) is A5's conservative answer;
   when B–G wire real settlement arms, either give the pass a season filter or route
   reconcile to the scheduler only — an orchestrator ruling then.

## Final test counts

End-of-build sweeps (offline env, `systemd-run --scope -p CPUQuota=45%`, basetemp
`/tmp/claude-0/a5-basetemp`):

- **tests/unit, split by directory: 3,315 passed.** Each command < 10 min; `editing`,
  `rendering` and `tests/integration/v3` exceeded 590 s as single directory runs →
  **split by file**, as the test rules direct (recorded). Per section: analytics 67 ·
  api 30 · budget 237 · community 69 · core 455 · editing 97 · llm 123 · memberships 69 ·
  pipeline 100 · publishing 271 · qa 186 (8:09, closest to the cap) · references 67 ·
  registry 312 · rendering 523 · research 48 · review 365 (incl. the 64-row TabVector
  suite) · scaffold 9 · story 71 · testing_harness 143 · workers 46 ·
  `test_lock_tracer.py` 27.
  (`tests/unit/editing/test_variants_support.py` and
  `tests/unit/rendering/test_routing_support.py` are documented "not a test module"
  support files: per-file runs collect nothing (pytest exit 5, no failure); they collect
  nothing inside directory runs too.)
- **tests/integration/v3: 391 passed** (24 files, run per file after the directory run
  exceeded 590 s). One load flake, green twice on immediate rerun:
  `test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues` failed
  once in the file-split sweep — the sleep job was still QUEUED when the publication job
  finished; the test asserts the freshly-booted `w-prod` worker has *claimed* its sleeper
  by then with no retry window, and under the 45% CPU scope the subprocess boot lost the
  race. The file then passed **15/15 twice** (84.8 s and 88.7 s). Pre-existing at the A4
  base (A5's diff is additive UI code; nothing the lanes use is touched). Not patched —
  a patch would change A4's test code; Mission Control card candidate: give the claim
  assertion a bounded wait.
- **tests/contract: 478 passed** (no drift).
- **make lint: green** — `ruff check src tests tools`: "All checks passed!";
  `ruff format --check`: "688 files already formatted".

## Resume here

Nothing left for the builder. P0–P7 committed (`dd5154c`, `d919613`, `c31ab45`,
`0775b4e`, `1ded1d0`, `995e655`, `b5ac3de`) plus the post-P7 fixes `f13e5fb`
(mini-stepper rule order) and `93c69a8` (dismissed-wait marker). Final sweeps green
(counts above), `make lint` green, the report complete — including finding 1 (A3's
season-global `run_recovery_pass`) and pending-ruling 1. Next: the orchestrator's gate
(`make check`) and the one Codex review covering the design note and the code together.

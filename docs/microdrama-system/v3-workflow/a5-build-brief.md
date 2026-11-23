# A5 build (GLM): the V3 UI shell — typed progress, selected episode, Home/waiting/recovery/costs/amendment screens, polling

Orchestrator: Opus, 19 Nov 2026.
- **Base:** the A4 head, in a fresh worktree the launcher created for you. **HEAD is the A4 head
  the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's
  first content line. (At brief time the A4 head was `e8ceefd` on `feat/a0d-gateway`; if your
  `git rev-parse HEAD` differs, the launcher's head wins — record it, do not "fix" it.)
- **Design note:** for A5 it is written **with the diff** (phase-A spec §10). There is no separate
  critique. You write the note first, in package P0, and the build's one Codex review covers the
  note and the code together.
- **Risk:** display layer, but it is the operator's only surface — a wrong status drives a wrong
  decision. A-T7 is the acceptance, **with real routes and templates**.
- **Scope: A5 only.** Anything A5 needs from A1–A4 that they lack goes in the report as a
  **finding** — never a change into their code.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:

1. **`phase-A-spec.md`**:
   - §10's A5 row: "UI shell: typed progress, selected episode,
     Home/waiting/recovery/costs/amendment screens, polling";
   - §11's **A-T7** (V3-AT-1; R-11.2..11.5): typed `TabVector` for every combination; selected
     episode; open vs unopened gates; status precedence; one primary action per tab; unavailable
     phases; polling without overlap, with a visible recovery from a failure;
   - §2.5 (gate activation: a gate is open **only** when its phase handler activates it with a
     binding; "waiting for you" = open activations without a decision; future gates are never
     shown as open);
   - §3 (`season_tracks` / `episode_tracks`; `track_waits(scope, track)` and its wait kinds —
     `WAITING_QUOTA` / `WAITING_PROVIDER` / `WAITING_BUDGET` with `retry_at`,
     `BLOCKED (reconcile)`, `BLOCKED (failed)`; several waits show together);
   - §5.5–§5.6 (forecasts; the Costs page quantities: cash, accrued/unsettled, reserved
     exposure, attribution — separate, never merged; setup counted once; the
     subscription/LLM-estimate/quota panels) — A5 renders what A2's Costs data API serves;
   - §7.2–§7.3 (`effective_approval` — the UI's authority reads go through it; the amendment
     plan/impact and Confirm commands whose screens A5 wraps);
   - §6 (lock order — your note's audit row).
2. **`SPEC-v3.md`**: §3.1–§3.2 (the UI: the header with tabs 1–10 plus Launch, each with a
   status icon and progress bar; the **seven** tab statuses; tabs 5–9 act on a **selected
   episode**; **at most one primary action per tab** (N18) — `Next` only navigates past a
   completed automatic stage and never approves, only gate buttons advance gates, a disabled
   button shows its reason; the operations screens; the Home page list; **poll the extended
   `progress.json` every 5 s while the page is visible, in vanilla JS** — the ARISA SFW picks
   pattern; per tab: route, scope, progress denominator, primary action, plus empty/loading/
   error/waiting states); §2 + §2.1 (the tab/gate crosswalk; N19: tabs show metadata as 8 and
   review as 9, but **the labels on screen keep the operator's names**); §11 (cost and quota
   reported separately, never summed blindly); §12.6 (the amendment impact screen **shows the
   cost first**).
3. **`REQUIREMENTS.md` R-11.2–R-11.5** (stepper; episodes board with per-episode mini-steppers;
   "waiting for you" always obvious — badge + Home list, no step advances past a gate without a
   click; live progress, costs per step/episode/season, **season total vs budget**).
4. **`DECISIONS.md` D5, D6** (the UI lives at dramabox.aivora.agency — DNS/TLS/deploy stay
   operator-authorised, mock staging stays; the checkout-style stepper with tabs 1–10, per-step
   progress bars, and the "which steps need your click" rule).
5. **`A4-design-note.md` + `a4-build-REPORT.md`**: what A5 consumes — the amendment routes
   (`POST /v3/seasons/{season_id}/amendments/impact` and `.../confirm`, JSON only, **A5 owns the
   screens**), `approval_is_effective` / `effective_approval` (reader row 9 is the UI), and A4's
   lock rulings (a readonly display read takes no locks — the `plan` precedent).
6. Supporting, same directory: `A1-design-note.md` v1.4 (§4 contracts; §5 the decision
   transaction, human sessions and CSRF; §2 the `gate_activations` / `track_waits` DDL),
   `A2-design-note.md` v1.5 §6 (the Costs data API: `SeasonCostsV3`), `A3-design-note.md` v1.3
   (§3 waits; recovery in `core/v3_recovery.py`), `LOCK-ORDER.md` v1.3, and the existing code
   surface at your HEAD: `review/api.py` (route composition, `_page_principal`,
   `_refuse_non_human_route`, the V1 `progress.json` routes), `review/v3_api.py`
   (`build_v3_router`, `build_v3_amendment_router`), `review/progress.py` (`ProgressProjection`,
   `SeasonProgressView` / `EpisodeProgressView`), `review/templates/`, `budget/api.py`
   (`GET /v3/seasons/{season_id}/costs`, `GET /episodes/{episode_id}/costs`).

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase A.

## What A5 is (and is not)

- A5 is the **shell**: one typed read model (the `TabVector`), the screens that render it, the
  poll, and form wrappers over the **existing** commands and services. **Real routes and real
  templates** (A-T7's gate): every operator screen is served by a route in the composed app and
  rendered from a Jinja template — no JSON-only stubs where the spec names a screen.
- A5 is **not** the per-phase tab contents: steps' work screens arrive with phases B–G, and in
  phase A those tabs render **unavailable with a reason** (A-T7 "unavailable phases"). Not the
  Launch calendar (§9, phase F), not the Extension screen (§4.3), not the Bot (A6a), not the
  scheduler (A6b), and **not V1 UI** — V1 routes and templates stay byte-for-byte unchanged.
- **No new command-table rows and no new authority reads.** A5 renders state and posts to the
  existing decision/amendment/recovery services through the human-session + CSRF surface. If a
  screen needs a command that does not exist, that is a finding, not a new command.

## Packages (commit each one; never amend)

- **P0: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/A5-design-note.md`**
  (≤ 400 lines), written before any code. It lives in the **main checkout** beside the other
  notes, like the report. **Do not commit it there.** The orchestrator commits docs in the main
  checkout. Your commits are code, in the worktree only. The note contains:
  - **The `TabVector` contract** (registered in `contracts/v3.py`): per tab — the tab key
    (1–10 + Launch), the scope (season / selected episode), the status enum (**exactly
    §3.2's seven**: not started; running with a percent; waiting for you; done; locked;
    waiting for quota; blocked), the progress denominator, the **single primary-action
    descriptor** (label, route, enabled, disabled-reason), and the unavailable-phase marker
    with its reason.
  - **Status precedence:** one rule order, written as a table, that resolves every conflicting
    signal (e.g. a running job on a tab whose gate is open; a quota wait and a blocked job on
    the same scope — several waits show together, §3).
  - **The combination matrix:** the enumerated grid of (track state × waits × gate activation ×
    decision × phase availability) the tests drive. "Every combination" means this matrix is
    finite, named and **exhausted by tests**, not sampled. State its size.
  - **The read model:** one module (`review/v3_progress.py`). Sources: `season_tracks` /
    `episode_tracks`, `track_waits`, open `gate_activations` (no decision, not superseded;
    future gates never open), `effective_approval` for locked badges, A2's costs views, A3's
    recovery candidates. Display reads take **no locks** (A4's `plan` precedent); state the
    staleness backstop for each screen.
  - **Selected episode:** carried in the URL (no server-side session state); how tabs 5–9, the
    header switcher and the Episodes board switch it; behaviour with no episodes (pre-STORY
    LOCK) and with a cancelled episode.
  - **Route inventory:** every new route (method, path, auth, CSRF or not) — the V3 progress
    endpoint(s), Home, the Episodes board, recovery and waits, costs, the amendment screens —
    plus the existing routes each screen links or posts to (`review/api.py`, `review/v3_api.py`,
    `budget/api.py`).
  - **Template inventory:** each new template under `review/templates/` and the base it
    extends; no edits to V1 templates.
  - **Polling:** the single-flight guard (a fetch in flight is never overlapped), the 5 s
    interval, gating on page visibility, and the **visible recovery** — a banner element that
    appears when a poll fails and clears when one succeeds; what the endpoint serves (a
    `VersionedPayload` with the revision the page last saw).
  - **Screen specs:** Home / waiting / recovery / costs / amendment — each with §3.2's fields
    (route, scope, progress denominator, primary action, empty/loading/error/waiting states).
  - **V1 unchanged** list; **§ Lock order** (LOCK-ORDER v1.3: A5 adds no locking transactions —
    audit every route handler and say so lock by lock); **test plan** mapped test → A-T7
    clause; **open questions** (do not block: take the conservative reading, record it).
- **P1: the `TabVector` read model + contracts.** Pure computation, no routes. Tests:
  `tests/unit/review/test_v3_tab_vector.py` — the full combination matrix, the precedence
  order, open vs unopened gates (including a future gate never shown open), unavailable
  phases, the selected-episode variation, locked badges through `effective_approval`.
  (A-T7: typed vector, every combination, precedence, open vs unopened, unavailable phases.)
- **P2: the extended `progress.json` + the poll.** The V3 season progress endpoint — the tab
  vector, the waits, the selected episode, budget state, today's releases — as a registered,
  drift-free `VersionedPayload`; the client poll in vanilla JS on every V3 page (single-flight,
  visibility-gated, 5 s, the visible failure/recovery banner). Tests:
  `tests/integration/v3/test_ui_progress_endpoint.py`: the endpoint through the composed app
  (auth negatives — service credential refused, missing CSRF on unsafe methods, foreign owner
  `NotFound`; the contract shape; a fresh season's empty state) plus template assertions that
  the poll guard and the recovery banner are present and wired to the endpoint.
  (A-T7: polling without overlap, visible recovery; R-11.5 live progress.)
- **P3: Home, the Episodes board, selected episode, tabs.** The header (tabs 1–10 + Launch,
  status icon + progress bar, the "waiting for you" badge — R-11.4), the Home page (waiting for
  you; running; blocked; quota waits; today's releases; budget state), the Episodes board (each
  episode's mini-stepper for tabs 5–9 + status — R-11.3), the episode switcher; **at most one
  primary action per tab** (N18: `Next` only navigates past a completed automatic stage and
  never approves; a disabled button shows its reason); links into A1's gate decision screens
  for every open activation. Tests: `tests/integration/v3/test_ui_shell.py` — real routes and
  templates: every TabVector status rendered in the header; the badge appears exactly when an
  activation is open; tabs 5–9 scope to the selected episode; an unavailable-phase tab shows
  its reason and no enabled action; the V1 pages render byte-for-byte unchanged.
  (A-T7: selected episode, one primary action; R-11.2/R-11.3/R-11.4.)
- **P4: the Recovery and waits screens.** Recovery: blocked/unknown units with retry,
  reconcile and resolve, from A3's `discover_recovery_candidates` / `run_recovery_pass`
  (`core/v3_recovery.py`). Waits: the quota/provider screen listing
  `WAITING_QUOTA` / `WAITING_PROVIDER` / `WAITING_BUDGET` with `retry_at`, from `track_waits`.
  Actions post through the human-session + CSRF surface to the existing services. Tests:
  `tests/integration/v3/test_ui_recovery.py` — candidates listed with their classification;
  each action's route (auth negatives; a foreign scope `NotFound`); the waits screen shows
  several concurrent waits together (one job resuming does not clear another's wait, §3).
  (A-T7: a visible recovery path; R-11.4.)
- **P5: the Costs screen.** Renders A2's Costs data API (`GET /v3/seasons/{season_id}/costs`,
  `GET /episodes/{episode_id}/costs`): the separate quantities (cash; accrued/unsettled;
  reserved exposure; attribution — never merged), setup counted once, the
  subscription-allocation, LLM-estimate and quota panels, costs per step/episode/season and
  **season total vs budget** (R-11.5). No summing across SPEC-v3 §11's families. Tests:
  `tests/integration/v3/test_ui_costs.py` — the panels render from a seeded ledger; the
  quantities stay separate on the page; the V1 costs views unchanged.
  (A-T7's real-routes-and-templates gate on the costs surface.)
- **P6: the Amendment screens (impact + Confirm).** Over A4's JSON routes: the impact screen
  **shows the cost first** (§12.6), then the closure (invalidated units, affected scopes,
  superseded approvals) and the shown `impact_sha256` + scope revision; Confirm is a
  human-session + CSRF form that repeats the shown hash and revision through the same service
  call (the A1 pattern: the JSON route stays canonical, the form builds the same command); a
  stale impact or moved revision surfaces as a **visible refusal** with the operator's next
  step (re-open the impact screen), never a raw stack trace. Screens:
  `GET /ui/v3/seasons/{season_id}/amendments` (list + new-impact form) and the confirm form
  route. Tests: `tests/integration/v3/test_ui_amendments.py` — impact renders cost-first;
  confirm happy path; the stale-impact refusal visible; CSRF / service-credential /
  foreign-owner negatives; `NOT_AVAILABLE` (no dependency providers registered in phase A)
  renders as an explanation, not an error. (SPEC-v3 §12.6; A-T7's gate on this surface.)
- **P7: A-T7 in full, end to end.** `tests/integration/v3/test_a5_at7.py` — the acceptance
  matrix through the real composed app (real routes, real templates, real login): one named
  test per A-T7 clause: the every-combination matrix through the rendered header; selected
  episode; open vs unopened gates; precedence (conflicting signals resolved by the one rule
  order); one primary action per tab (probe every tab in every matrix state: exactly one
  enabled primary action, or a disabled one with its reason); unavailable phases; the poll
  endpoint and the visible recovery. Plus a V1-unchanged sweep of the existing review UI
  suites.

**Not in A5:** the per-phase work screens (B–G); the Launch calendar (F); the Extension screen;
the outbox and Bot (A6a); the scheduler (A6b); any change to V1 UI; any change to A1–A4 code
(a gap there is a finding in the report, not a patch).

## Migrations

A5 is a display shell: **plan for zero migrations.** If the note proves one unavoidable, it
starts at **0037** — the head at the A4 base is `0036_v3_amendments.sql`; re-audit the migration
tail at your HEAD (`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`) and
record it in the note and the report. 0001–0036 bytes are never touched.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a5-ui`, branch `feat/a5-ui`, created by the launcher
from the A4 head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **Resume:** write `a5-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/`
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a5-build-REPORT.md`); you do not
  commit it, and you do not commit `A5-design-note.md` either.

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
  `--basetemp=/tmp/claude-0/a5-basetemp`. No interactive pytest flags. `make lint` before
  every commit.
- The tracer stays in enforce mode. A5 adds no transactions; if a route handler ever needs one,
  it goes through the existing services and the note's lock-audit row records it. A blanket
  tracer registry entry is a defect.
- Offline only. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No DNS, TLS or domain activation (D5 is operator-authorised;
  staging stays at 127.0.0.1:8093).
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a5-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- the A-T7 clause → test mapping;
- the route and template inventory as built;
- the V1-unchanged proofs;
- deviations;
- **findings** (anything A5 needed from A1–A4 that they lack);
- pending-ruling items;
- "Resume here".

Top marker when done: `A5: ALL PACKAGES DONE`. Final message: one line per package (commit and
what it proved), then the final test counts.

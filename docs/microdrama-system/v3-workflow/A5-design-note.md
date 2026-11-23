# A5 design note: the V3 UI shell — TabVector, screens, poll

**v1.0, 19 Nov 2026.** Author: GLM build session. Written with the diff (phase-A spec §10:
no separate critique; the one Codex review covers note and code).

**Inputs:** phase-A-spec §10 (A5 row), §11 A-T7, §2.5, §3, §5.5–5.6, §7.2–7.3, §6; SPEC-v3
§3.1–3.2, §2–2.1 (N19), §11, §12.6; REQUIREMENTS R-11.2..R-11.5; DECISIONS D5/D6; A4 note +
report; A1 note §4–§5; A2 note §6; A3 note §3–§4; LOCK-ORDER v1.3. Code refs relative to
`microdrama/src/microdrama/`, at base `ec6b96c` (`feat/a5-ui`, the launcher's A4 head).
**Migration tail re-audited at HEAD: `0036_v3_amendments.sql`. A5 adds zero migrations.**

**Principle:** A5 is the shell — one typed read model (the `TabVector`), the screens that
render it, one poll, and form wrappers over the **existing** services. No new command-table
rows, no new authority reads, no locks.

---

## 1. The `TabVector` contract (`contracts/v3.py`)

```python
class TabStatus(StrEnum):          # EXACTLY SPEC §3.2's seven, no more
    NOT_STARTED = "not_started"
    RUNNING = "running"            # with percent (progress_bp)
    WAITING_FOR_YOU = "waiting_for_you"
    DONE = "done"                  # ✓ an automatic stage completed
    LOCKED = "locked"              # 🔒 a gate approved
    WAITING_FOR_QUOTA = "waiting_for_quota"   # ⏳ quota/provider/budget waits
    BLOCKED = "blocked"            # ⚠

class TabProgress(ContractModel):
    required: int = 0              # the denominator, always explained
    accepted: int = 0
    progress_bp: int | None        # None = indeterminate, never fabricated
    basis: str = ""                # why this denominator (V1 projection's truth rule)

class TabPrimaryAction(ContractModel):
    label: str                     # operator's words
    route: str                     # GET navigation or POST form target
    enabled: bool
    disabled_reason: str | None    # shown when not enabled (SPEC §3.2/N18)

class TabVector(VersionedPayload):
    tab: str                       # "1".."10" | "launch"
    label: str                     # operator's names (N19): Script Maker, …, Launch
    scope: Literal["season", "episode"]
    status: TabStatus
    status_reason: str | None      # the deciding signal, human words
    progress: TabProgress
    primary_action: TabPrimaryAction
    gate: GateType | None          # the tab's gate, if any (§2 crosswalk)
    unavailable_reason: str | None # the unavailable-phase marker
    waiting_for_you: bool          # the badge (R-11.4); True iff rule 2 fired
```

Structurally "at most one primary action per tab" (N18): the vector carries exactly one
`primary_action`, either enabled or disabled-with-reason. `Next` is only ever emitted for a
tab whose automatic stage is `done`, routes to the next tab's page, and never posts a
decision; gate tabs emit `Decide …` linking A1's existing decision screen
(`GET /ui/v3/seasons/{season_id}/gates/{gate}`) only while their activation is open.

Tab → scope/gate (SPEC §2; N19: tab 8 = metadata "Captions/hashtags/thumbnail", tab 9 =
"Review + approve", labels keep the operator's names):

| tab | label | scope | gate | "done" position (track state ≥) |
|-----|-------|-------|------|-------------------------------|
| 1 | Script Maker | season | SEASON_CONCEPT | LOCKED (locked via gate) |
| 2 | Bible | season | — (reviewed at STORY LOCK) | BIBLE |
| 3 | Episode builder | season | STORY_LOCK | STORY_LOCKED (locked via gate) |
| 4 | Character bible | season | CAST_LOCK | CAST_LOCKED (locked via gate) |
| 5 | Directing | episode | — | production DIRECTED |
| 6 | I2V + voice | episode | — | RENDERING |
| 7 | Edit | episode | — | EDITING |
| 8 | Captions/hashtags/thumbnail | episode | — (reviewed at Gate 2) | DRAFTING |
| 9 | Review + approve | episode | EPISODE_FINAL | APPROVED (locked via gate) |
| 10 | Teaser | season | TEASER_FINAL | planning CAST_LOCKED + teaser done (phase G) |
| launch | Launch | season | LAUNCH | release COMPLETE |

Phase A: **every tab's work screen is unavailable** (reason names its phase: "the Directing
work screen ships with phase D"); only the gate-driven statuses, waits and track positions
are live. Tab 10's "done" needs phase G's teaser artifacts, so in phase A tab 10 is
`locked` after an effective TEASER_FINAL approval and otherwise positioned by the planning
track; recorded as OQ-A2.

## 2. Status precedence — the one rule order

Evaluated top-down; **first match wins**. One table resolves every conflicting signal:

| # | Condition (all reads scoped to the tab's scope + its track) | Status |
|---|---|---|
| 1 | a `track_waits` row of kind `BLOCKED_RECONCILE`, `BLOCKED_FAILED` or `CANCELLED` | `blocked` |
| 2 | an **open** `gate_activations` row (no `gate_activation_events`) covers the scope: the tab's own gate on its scope, or any season-scope gate (a season gate covers every scope, `v3_scope_wait` semantics) | `waiting_for_you` |
| 3 | a `track_waits` row of kind `WAITING_QUOTA` / `WAITING_PROVIDER` / `WAITING_BUDGET` (retry_at shown) | `waiting_for_quota` |
| 4 | a non-terminal job (QUEUED/RUNNING/WAITING_EXTERNAL) on the scope+track | `running` |
| 5 | `effective_approval(tx, gate=tab.gate, scope)` returns an approval | `locked` |
| 6 | the track state is at/past the tab's "done" position (§1 table) | `done` |
| 7 | otherwise | `not_started` |

- Rule 1 before 3: a quota wait AND a blocked job on one scope → `blocked`; **both waits
  still show together** in the vector's `waits` source and on the waits screen (§3).
- Rule 2 before 4: a running job on a tab whose gate is open → `waiting_for_you` (the
  operator's click is the scarce action; the job keeps running).
- Rule 5 is A4's reader (note §2.1 row 9): a REVISE/REJECT answer or a **superseded**
  APPROVE answers None → the lock badge vanishes; the tab then falls to rule 6/7 by
  position. That is the intended amendment semantics.
- **Open vs unopened (§2.5):** a gate is *open* only through a real activation row; a gate
  whose turn has not come is **never** displayed as open (no inferred "pending"); a
  SUPERSEDED/DECIDED activation is not open. Future gates show `not_started`.
- Rule 2 for tabs 5–9: an open EPISODE_FINAL activation on the **selected** episode (or a
  season gate) fires; other episodes' activations do not.

## 3. The combination matrix (finite, named — exhausted, not sampled)

Signal dimensions the tests drive: **P** = track position (before / at / past);
**G** = gate activation (none / open / decided-approve / decided-nonapprove /
approve-then-superseded); **W** = waits (∅ / quota / provider / budget / reconcile /
failed / cancelled / {quota+budget together} / {reconcile+quota together});
**J** = jobs (none / queued+running / with-succeeded); **F** = phase availability
(available / unavailable — phase A: always unavailable); **E** = selected episode
(none-pre-LOCK / valid / cancelled / foreign).

The matrix is the **52 named rows** in `tests/unit/review/test_v3_tab_vector.py::MATRIX`
(seeded per row, asserted for status, precedence, badge, action, unavailable marker):
- season gate tab 3 (STORY_LOCK, the exemplar): P{at,past,before} × G{none, open,
  approve, revise, approve+superseded} minus duplicates = 11 rows, + W{quota, provider,
  budget, reconcile, failed, cancelled, quota+budget, reconcile+quota} = 8 rows, +
  precedence pairs (open-gate-vs-quota, blocked-vs-open-gate, running-vs-open-gate) = 3,
  + J{running, queued, succeeded-only} = 3 → 25;
- the other season gates (1 SEASON_CONCEPT, 4 CAST_LOCK, 10 TEASER_FINAL, launch LAUNCH):
  G{none(open mirror via W rows), open, approve} + launch's release position = 9;
- season automatic tab 2 (Bible): P{before, at, past} + W{quota, reconcile} + the
  past-keeps-done-under-later-wait pair = 6;
- episode tabs (5–9, selected episode): positions for 5/6/7/8 = 5, EPISODE_FINAL
  {open, approve, approve+superseded} = 3, W/J {running, quota, reconcile,
  done-keeps-under-later-wait} = 4 → 12; plus the every-row F availability cross-cut.
Size = 25 + 9 + 6 + 12 = **52** (`test_matrix_size` asserts it). E (none / cancelled /
foreign) and F (unavailable) are cross-cutting standalone tests. Every §2 rule
boundary (1v3, 2v4, 5v6) is a named row pair; every `TabStatus` value appears in
≥2 rows (`test_matrix_covers_every_status`).

## 4. The read model — `review/v3_progress.py`

`V3ProgressProjection` (constructed with `db`, `budget: BudgetService`): plain reads in
one `db.transaction(readonly=True)`; **no locks** (A4's `plan` precedent). Sources:
`season_tracks` / `episode_tracks` (+ `episodes`), the `track_waits` view (0031),
`gate_activations` (+ `gate_activation_events`, `approval_events` through
`effective_approval`), V3 jobs (`work_scope` columns), `platform_posts` (today's
releases), A2's `budget.reports.season_forecast` + account counters. Output payloads
(module-local like V1's, reusing `VersionedPayload`):

```python
class WaitRow(VersionedPayload):      # one track_waits row, displayed
    track; wait_kind; effective_at; job_id; operation_id; cause;
    episode_id; extension_id; dismissed
class BudgetStateV3(VersionedPayload): # Home "budget state" + season total vs budget
    phase; committed_micro_usd; setup_committed_micro_usd; effective_cap_micro_usd;
    forecast_micro_usd; capacity_micro_usd; paid_dispatch_blocked
class ReleaseTodayRow(VersionedPayload):
    post_id; episode_id; platform; release_slot; state; local_time; iana_zone; scheduled_utc
class EpisodeBoardRow(VersionedPayload):   # the board + switcher + mini-stepper
    episode_id; episode_number; production_state; release_state; cancelled;
    revision; mini: list[TabStatus]        # tabs 5–9, the same rule order
class V3SeasonProgress(VersionedPayload):  # the poll payload (registered, drift-free)
    season_id; scope_revision; content_revision; planning_state; release_state;
    tabs: list[TabVector]; waiting_for_you: list[WaitingItem]   # open activations w/ links
    waits: list[WaitRow]; budget: BudgetStateV3; today_releases: list[ReleaseTodayRow];
    episodes: list[EpisodeBoardRow]; selected_episode_id: UUID | None
```

The season progress read: ownership first (`require_season_access` → foreign owner
`NotFound`), then `require_workflow('v3')` (a V1 season → `WorkflowMismatch`). **Staleness
backstop** (every screen): plain reads render the page; the 5 s poll re-reads; every
command revalidates under its own locks (A1 §5, A4 §4) — the screen never promises
serialisation. `today_releases`: posts of the season's episodes with
`scheduled_utc ∈ [today 00:00 UTC, +24h)` (OQ-A1).

## 5. Selected episode — in the URL, no server session state

Carried as `?episode=<uuid>` on Home and the tab pages. Tabs 5–9 and their vectors are
computed against it. The header switcher (a `<select>` of board rows, posted as GET) and
every Episodes-board row link to the same URL with the id set. Behaviour: **no episodes
(pre-STORY LOCK)** → tabs 5–9 `not_started`, action disabled "no episodes yet — STORY LOCK
creates them"; **cancelled episode** → rule 1 (`CANCELLED` wait) → `blocked`; an id that is
not one of the season's episodes → `NotFound` (a foreign probe learns nothing); absent →
the first episode of the season (recorded OQ-A3: default to first, not last).

## 6. Route inventory (new; every one human-session; CSRF on unsafe methods)

| Method, path | Purpose | Auth shape |
|---|---|---|
| `GET /ui/v3/seasons/{sid}/progress.json` | the V3 poll payload (`V3SeasonProgress`) | JSON principal chain: bearer-first refusal (a service credential is 403), `require_human_owner`, `require_season_access` |
| `GET /ui/v3/seasons/{sid}` | Home (+`?episode=`) | page principal (303 → login); owner-scoped |
| `GET /ui/v3/seasons/{sid}/episodes` | the Episodes board | page principal |
| `GET /ui/v3/seasons/{sid}/recovery` | recovery screen | page principal |
| `POST /ui/v3/seasons/{sid}/recovery/reconcile` | run one `run_recovery_pass` (A3) — **refused visibly if any other season has pending recovery** (the pass is season-global; an owner's button must never settle another scope — finding 1 in the report) | page + CSRF → existing service |
| `POST /ui/v3/seasons/{sid}/recovery/resolve` | `resolve_reconciliation` (RESUME/SUCCEEDED/FAILED + evidence) | page + CSRF → existing service |
| `GET /ui/v3/seasons/{sid}/waits` | quota/provider/budget waits screen | page principal |
| `GET /ui/v3/seasons/{sid}/costs` | Costs screen (renders A2's data) | page principal → `budget.season_costs` |
| `GET /ui/v3/seasons/{sid}/amendments` | amendment list + new-impact form | page principal |
| `POST /ui/v3/seasons/{sid}/amendments/impact` | impact screen (cost first) | page + CSRF → `v3_amendments.plan` |
| `POST /ui/v3/seasons/{sid}/amendments/confirm` | Confirm (repeats shown hash+revision) | page + CSRF → `v3_amendments.confirm` |
| `GET /ui/v3/progress.js` | the poll script (static bytes, CSP-safe: `default-src 'self'` blocks inline) | none (no data; served from `self`) |

Existing routes consumed (linked or posted to, never redefined): A1's
`GET/POST /ui/v3/seasons/{sid}/gates/{gate}[/decision]` and
`POST /v3/seasons/{sid}/gates/{gate}/decision` (decision screens — every open activation
links there); A4's `/v3/seasons/{sid}/amendments/{impact,confirm}` (JSON canonicals);
`GET /v3/seasons/{sid}/costs`, `GET /episodes/{eid}/costs`; login/logout. "Retry" on the
recovery screen is `resolve` with RESUME (A0's operator resume; no separate requeue
command exists — using it is recorded as OQ-A4, not a new command).

## 7. Template inventory (all new, under `review/templates/`; V1 files untouched)

| Template | Extends | Renders |
|---|---|---|
| `v3_base.html` | `base.html` | the V3 header (tabs 1–10 + Launch, icon + progress bar + waiting-for-you badge), the episode switcher, the poll `<script>` and the recovery banner `#v3-poll-status` |
| `v3_home.html` | `v3_base.html` | waiting for you / running / blocked / quota waits / today's releases / budget state |
| `v3_episodes.html` | `v3_base.html` | per-episode mini-steppers (5–9) + status + switch links |
| `v3_recovery.html` | `v3_base.html` | candidates + classification + actions |
| `v3_waits.html` | `v3_base.html` | all waits, several together, retry_at |
| `v3_costs.html` | `v3_base.html` | the §5.6/§11 panels |
| `v3_amendments.html` | `v3_base.html` | applied list + new-impact form + NOT_AVAILABLE explanation |
| `v3_amendment_impact.html` | `v3_base.html` | **cost first**, closure, shown hash+revision, Confirm form, stale refusal block |

## 8. Polling (vanilla JS, the SFW picks pattern)

One script element in `v3_base.html` pointing at `/ui/v3/progress.js` (§6's last row;
`base.html`'s CSP has no `script-src`, so `default-src 'self'` applies and inline scripts
are blocked — the script is served from `self`). Behaviour: `setInterval` 5 s; the handler
is **single-flight**
(`let inFlight = false; if (inFlight) return;`); skipped while
`document.visibilityState !== 'visible'`; fetches the season's `progress.json` with
`credentials: 'same-origin'`; on success clears `#v3-poll-status`; on failure shows it
(`Live update failed — showing data from <last success time>; retrying`). The page's
server-rendered tabs are refreshed by the script from the payload (progress-bar widths,
status classes, badge). The endpoint serves the full `V3SeasonProgress`
(`VersionedPayload`, revision = the scope revision pair); the client keeps the last-seen
revision on the element for debugging (no conditional requests in phase A — OQ-A5).

## 9. Screen specs (§3.2 fields: route, scope, denominator, primary action, four states)

| Screen | Route | Scope / denominator | Primary action | Empty / loading / error / waiting |
|---|---|---|---|---|
| Home | `GET /ui/v3/seasons/{sid}` | season; denominator = per-tab `TabProgress` | the top "waiting for you" item's Decide link (one); else disabled "nothing needs you" | empty: fresh season copy ("create work from phase B"); loading: server render (no skeleton); error: `error` block re-render (4xx/5xx); waiting: the waits section with retry_at |
| Episodes board | `…/episodes` | per episode; mini-stepper 5–9 | per row: "select" link (navigation) | empty: "no episodes before STORY LOCK"; error: block; waiting: per-episode status text |
| Recovery | `…/recovery` | season; units = candidates | `Run recovery pass` (reconcile); per row `Resolve` | empty: "no blocked or unknown units"; error: disposition text is shown verbatim; waiting: n/a |
| Waits | `…/waits` | season; units = wait rows | none (informational; a dismissed alert is hide-only) | empty: "nothing is waiting"; waiting: retry_at column |
| Costs | `…/costs` | season (per-account/step panels); season total vs budget | none | empty: "no budget accounts yet (pre-approval)"; error: block |
| Amendments | `…/amendments` (+ impact/confirm POSTs) | season; units = applied amendments | `Compute impact` (form) | empty: "no amendments applied"; NOT_AVAILABLE: explanation panel; stale: visible refusal + "re-open the impact screen" |

Costs screen truth rules: cash / accrued-unsettled / reserved exposure / attribution are
**separate columns, never summed** (§5.6); setup appears once (its own panel, and inside
the season envelope); subscription, LLM-estimate and quota panels separate (§11 a–d);
season total vs budget = `BudgetStateV3.committed vs effective_cap` + the forecast panel;
no cross-family totals are computed anywhere in the template.

## 10. V1 unchanged

- No V1 route, handler or template file is edited (`git diff --stat` names only new files
  + `contracts/v3.py`, `review/v3_progress.py`, `review/v3_ui.py`, `api/compose.py`).
- V1 `progress.json`, `SeasonProgressView`, `ProgressProjection` untouched (V3 rows
  already refused there, A1V-11). V1 pages cannot gain the poll: only `v3_*` templates
  include it.
- Proofs: the V1 UI suites unedited (P7) + a V1 page render asserting no V3 artifacts.

## 11. § Lock order (LOCK-ORDER v1.3) — A5 adds no locking transactions

Audited route by route: every A5 handler is (a) a `readonly=True` display read (no locks —
the A4 `plan` precedent), or (b) a thin wrapper calling an existing audited service
(`V3DecisionService.decide` — A1 §5; `V3AmendmentService.plan/confirm` — A4 §5;
`JobService.resolve_reconciliation` — A3; `run_recovery_pass` — A3 §4). No route opens a
`db.transaction()` that is not readonly; no tracer registry entry; if a future screen
needs its own write, it goes through a service and re-audits here.

## 12. Test plan (mapped to A-T7 clauses; real PostgreSQL, offline env)

| Tests | A-T7 clause |
|---|---|
| `tests/unit/review/test_v3_tab_vector.py`: all 66 matrix rows, precedence pairs, open-vs-unopened (incl. future gate never open), unavailable phases, selected-episode variations, locked badges through `effective_approval` (incl. superseded → not locked) | typed vector; every combination; precedence; open vs unopened; unavailable phases |
| `tests/integration/v3/test_ui_progress_endpoint.py`: composed-app auth negatives (service credential 403, missing CSRF on unsafe, foreign owner NotFound), contract shape, fresh-season empty state, template poll-guard/banner assertions | polling without overlap (client guard present + wired), visible recovery (banner), R-11.5 live progress |
| `tests/integration/v3/test_ui_shell.py`: every status rendered in the header; badge exactly when an activation is open; tabs 5–9 scope to the selected episode; unavailable tab shows reason + no enabled action; V1 pages render unchanged (no V3 artifacts) | selected episode; one primary action; R-11.2/R-11.3/R-11.4 |
| `tests/integration/v3/test_ui_recovery.py`: candidates + classification; action routes' auth negatives + foreign scope NotFound; waits screen shows concurrent waits together | visible recovery path; R-11.4 |
| `tests/integration/v3/test_ui_costs.py`: panels from a seeded ledger; quantities separate; V1 costs unchanged | real-routes-and-templates gate (costs) |
| `tests/integration/v3/test_ui_amendments.py`: impact cost-first; confirm happy path; stale visible refusal; CSRF/credential/foreign negatives; NOT_AVAILABLE as explanation | §12.6; real-routes-and-templates gate (amendments) |
| `tests/integration/v3/test_a5_at7.py`: one named test per A-T7 clause through the composed app + the V1-unchanged sweep | all clauses end-to-end |

## 13. Open questions (conservative reading taken, never blocking)

| # | Question | Reading taken |
|---|---|---|
| OQ-A1 | "Today's releases" timezone | UTC date of `scheduled_utc`; the row's own `local_time`/`iana_zone` displayed beside it |
| OQ-A2 | Tab 10 "done" without phase G artifacts | locked via effective TEASER_FINAL; otherwise planning position; phase G refines |
| OQ-A3 | Default selected episode | first episode of the season (episode_number, id order) |
| OQ-A4 | "Retry" action | `resolve_reconciliation(RESUME)` (A0's operator resume); no new requeue command |
| OQ-A5 | Poll conditional requests | full payload every 5 s; revision carried for the client only |
| OQ-A6 | `run_recovery_pass` arms in phase A | composition passes its arms (phase A: none) — the screen shows the honest dispositions; arms register with B–G |

— end of note —

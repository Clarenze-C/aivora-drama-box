# B6 design note: tabs 1–3 — Script Maker, Bible, Episodes — built into the phase A shell

**v0.1.10, 1 Dec 2026** (§17 lists every edit after v0.1; v0.1.10 is the fix round of the Codex review). Author: GLM build session. Written with the diff (phase-B spec §11: the B6 row
has no critique step; the one Codex review covers note and code — A5's precedent).

**Base:** `4650248` (`feat/b6-tabs`, the shipped `feat/b5-lock` head), worktree
`/root/AIVORA/drama-box/.scratch/b6-tabs`. `S/` = `microdrama/src/microdrama/`, `X/` =
`microdrama/tests/`. Every `file:line` below is at that base unless it says "as built".
**Migration tail at the base: `0081`–`0084` (last four; B1's 0080–0083 and B5's 0084). B6 adds
none.**

**Inputs:** phase-B-spec v0.7 (§0, §3, §4, §5, §6.2, §7.4, §9, §10, §11, §12 B-T12, §15, §20); SPEC-v3
v0.4.6 (§3.1, §3.2 N18, §4.1–§4.3); phase-A-spec v0.3 (§11 A5, A-T7); A5 note v1.0 in full; B2 note
§4, §8; B3 note §2.2, §7; B4 note §12; B5 note §3, §6, §7, §8–§8.1; `b5-build-REPORT.md` (hand-off,
pending items 4, 6, 19, 26, findings 6, 7, 14, 15, lessons L1–L34, the fix round);
`chains/a5/`, `chains/b4/` and `chains/b5/` (`REVIEW.md`, `FIX1_FINAL.md`, `CHECK.md` in each); `DECISIONS.md` (22 Nov OB-12..14; 24 Nov 16:20Z,
17:58Z, 20:55Z; 25 Nov 11:00Z, 17:10Z; 28 Nov 03:55Z, 12:15Z; 29 Nov 02:30Z, 04:15Z, 20:15Z).

**Principle:** B6 is the UI of steps 1–3 and nothing behind them — three pages in A5's shell, the rows
they need in A5's tab table, and thin wrappers over services that already exist. **No backend
transaction, no command, no migration, no LLM step, no contract** (`make contracts-check` stays
146 / 118 / 190). Status, waits and the `n%` bar come from A5's `V3SeasonProgress`; STORY LOCK's data
come from B5's `StoryLockView`; every write is A1's, B2's or B5's own transaction.

---

## 0. Step 0 at the base — rulings, drift, what is unchanged

### 0.1 The rulings (both RULED — `DECISIONS.md:832`, 29 Nov ~08:20Z; the brief's header carries them)

- **NR-1 — RULED: the default.** Three thin form endpoints in a new B6 module over the existing
  services: `POST /ui/v3/seasons/new`, `POST /ui/v3/seasons/{season_id}/story/decision` and
  `POST /ui/v3/seasons/{season_id}/story/reopen`. No new transaction, no migration. CSRF and owner
  scope on each; idempotent on a double submit; server-side refusal wherever the template disables.
- **NR-2 — RULED: option (A).** One composition row wires `StoryV3Service` into
  `S/pipeline/production.py`, so the production app serves the Tab 3 read model, the intake and the
  reopen routes. With it: a test that the production app (not only staging) serves every B6 page and
  form route, and that pages still degrade visibly when a read model is unavailable.

### 0.2 The anchor sweep (scripted: 174 anchors grepped at `4650248`)

Every anchor of the brief's code-surface table resolves at the brief's line except these — **drift,
recorded, not "fixed"**:

| Anchor as written | At `4650248` | Why |
|---|---|---|
| `story_lock_view.py` `TierUnit :88`, `EpisodeView :145`, `RoundView :223`, `StoryLockView :238`, `_partial_view :616`, `build_story_lock_view :687` | `:90`, `:147`, `:225`, `:240`, `:624`, `:695` (+2) | B5's fix round, finding 8 (`4650248`: the view reads the persisted binding document) |
| `b5_support.py` `lockable_scope :1037`, `require_decidable :1112`, `open_activation :1141`, `decision :1154`, `note :1317` … `revise :1362` | `:1163`, `:1238`, `:1267`, `:1280`, `:1443` … `:1488` (+126) | B5's fix round added `seeded_scope` above them |
| `v3_ui.py` the amendment impact's `new_idempotency_key :662` | `:681` (`:662` is its import line) | the brief's line check read the import |
| `v3_progress.py` `unavailable :663-666` | the assignment `:663-666`, the `TabVector` kwarg `:679` | both true; noted for the edit |
| `compose.py` the decision router `:277-283`, the story router `:291-297`, the UI router `:298-309` | the calls sit at `:279`, `:293`, `:300` — inside those ranges | no drift |

B5's check anchors (`season_rules.py:363`, `:748`; `demand_list.py:278`; `bible_revision.py:279`) are
the check's own, at the head it checked — this base.

**A5's UI modules are unchanged:** the log of `review/v3_ui.py`, `review/v3_progress.py` and
`review/templates/` since B4's shipped head `73cd50e` prints nothing.

### 0.3 B5's review, fix round and check (read at Step 0)

`chains/b5/REVIEW.md` NO-GO (8 BLOCKING); `FIX1_FINAL.md` closed 7; `CHECK.md` **`VERDICT: NO-GO`
with 4 open BLOCKING** → all four are P0.5's (§10). Finding 5 (the demand list) was already NEEDS
RULING in B5's round: it needs a field on B1's `LogicalDemandV3` and a regenerated schema — B6 may
not touch `S/contracts/` — so it stays NEEDS RULING here (§10, §15).

---

## 1. What B6 is, and is not

**Is:** `GET /ui/v3/seasons/new` (the intake page), three tab pages, three rows in A5's tab table,
three POST endpoints (NR-1), one wiring row in production (NR-2), the P0.5 carry-over fixes.
**Is not:** any new transaction, command, migration, LLM step or contract; the extension branch (B7);
`replace_v3_intake`, the standalone `edit_tier`; tabs 4–10 and Launch (C–G keep A5's marker and A1's
decision screen); the cost forecast and the image-volume projection (C's — Tab 3 shows them as
`NOT_AVAILABLE` and computes nothing); a client framework, inline script, WebSocket or SSE; any V1
route, handler or template.

A §10 state that seems to need a route B2–B5 do not provide is `NEEDS RULING`: the package stops on
its red test and the build continues with what does not depend on it.

## 2. Routes — one router, mounted once, before the UI router

**Default route names (the brief's fact 3; a recorded pending item).** Phase-B §10 writes
`/v3/seasons/{id}/script`, `/v3/seasons/{id}/bible` and `/v3/seasons/{id}/episodes`; the shell serves every page under `/ui/v3/`, and
`/ui/v3/seasons/{id}/episodes` is A5's Episodes board (the board that selects the episode for tabs
5–9 — not tab 3's work screen). The board keeps its route and its tests.

| Method, path | Package | Purpose |
|---|---|---|
| `GET /ui/v3/seasons/new` | P3 | the intake page (no season yet) |
| `GET /ui/v3/seasons/{season_id}/script` | P3 | Tab 1 — Script Maker |
| `GET /ui/v3/seasons/{season_id}/bible` | P4 | Tab 2 — Bible |
| `GET /ui/v3/seasons/{season_id}/episode-builder` | P5 | Tab 3 — Episodes (A5's own label, `_TAB_LABELS["3"]`) |
| `POST /ui/v3/seasons/new` | P6 | the intake form → 303 to the new season's Tab 1 |
| `POST /ui/v3/seasons/{season_id}/story/decision` | P6 | the gate forms (`gate` is a field: `SEASON_CONCEPT` or `STORY_LOCK` only) → 303 to the tab |
| `POST /ui/v3/seasons/{season_id}/story/reopen` | P6 | "Revise later" → 303 to the tab |

- **Where it is mounted:** `build_v3_story_ui_router(...)` in the new `S/review/v3_story_ui.py`,
  appended **once** in `S/api/compose.py::build_routers` (the one function every app calls — the
  `build_services` composition, `serve._build_app` and `production_components`), **before**
  `build_v3_ui_router`. A literal segment loses to a UUID path parameter registered earlier (probed:
  Home mounted first answers `422 uuid_parsing` for `/ui/v3/seasons/new`), so B6's router comes
  first and a test proves `GET /ui/v3/seasons/new` is the intake page.
- **The router's inputs:** `projection` (A5's), `story_v3=services.story_v3` (may be `None`),
  `decision=services.v3_decision`, `human_session`, `auth`, `csrf_token_for=None`. Its route class is
  `_refuse_non_human_route(auth)` (A5's UI router's own: a service credential is refused 403 before
  the body is read). `S/api/serve.py` is expected unedited.
- **Route-set pins** move with the package that adds the route (one commit): `B2_HEAD_ROUTES`
  (`X/unit/api/test_serve_entries.py:310`) and the literal V3 count there (`:396`) and in
  `X/integration/v3/test_b4_end_to_end.py:164-168` and `test_b5_end_to_end.py:210-214`:
  P3 56 / 25 → P4 57 / 26 → P5 58 / 27 → **P6 61 routes, 30 carrying `/v3`**.
- **Auth shape, every route:** page principal (an anonymous browser is sent to the login page by a
  303) over core's `human_session` dependency — CSRF from the `X-CSRF-Token` header or the
  `csrf_token` form field on every unsafe method (`S/core/http.py:50-61`). `require_human_owner` then
  A5's `_scope_check` (the owner probe and the `v3` workflow check, `v3_ui.py:316-323`) run before a
  season-scoped handler reads a field's meaning. No `from __future__ import annotations` in the
  router module (FastAPI resolves `Depends(human_session)` from module globals — `v3_ui.py:12-16`).

## 3. The read models of tabs 1 and 2 (P1 — `S/review/v3_story_views.py`)

Pydantic models **outside `S/contracts/`** (B5's P12 precedent) and two builders over plain reads on
**one `readonly=True` transaction**, through B1's `StoryV3Store.read` (`S/story_v3/store.py:54`:
re-validated, hash re-verified; `None` when absent; a bad row is a `Conflict`, never silently absent
content). The store is built over `services.db`, never the story service's own, so tabs 1 and 2
render wherever B1's table exists. **Every field is present in every state, a list is never `None`,
nothing is invented** — what does not exist yet reads as an explicit "not yet" value.

- **`build_script_maker_view(db, store, season_id) -> ScriptMakerView`**: `intake`
  (`present`, `mode`, `idea_line`, `genre_hints`, `tone_hints`, `requested_episode_count`,
  `version`), `round` (`present`, `round`, `generation_round`, `revision_note_keys`, `proposals[]`
  in slot order — every master §4.1 field, `slot`, `proposal_id` and `content_sha256`), `approved`
  and `approved_proposal`, `approval_note`.
- **The approved proposal (pinned).** The decision target is not a column of `approval_events`: the
  LOCK Approve passes its authority — `LockAuthorityV3(proposal_content_sha256, approval_event_id)`
  — into the bible job it enqueues (`S/story_v3/lock_gate.py:165-220`; the job's `causation_id` is
  the approval event). So: the approved proposal is the one whose canonical hash equals the LOCK
  authority's `proposal_content_sha256`, the authority being read from the sealed bible record when
  one stands, else from the generation bible job whose input carries it — both keyed to the approval
  A4's `effective_approval` answers for `SEASON_CONCEPT`. A superseded approval answers none. An
  approval whose hash matches no proposal of the current round is SAID so in `approval_note` — never
  shown as none, never guessed.
- **`build_bible_view(db, store, season_id) -> SeasonBibleView`**: `present`, the identity triple,
  `title_th`/`title_en`/`logline`, `sections[]` in Joey order (the record's own order — the model
  validator enforces it), `locations[]`, `characters[]` **with the effective tier**
  (`tiers.effective_tier_table` — B3's one derivation: a promoted role's standalone profile beside
  its key, `source="profile"`; a bible character's declaration, `source="bible"`), `extras_roles[]`,
  `secrets[]`, the story ledger (`promise`, `payoff_debts[]`, `escalations[]`),
  `initial_continuity`, `tbd[]`, and `job` — the generation bible job as it stands (`present`,
  `status`, `error_code`, `detail`).
- **Which bible job:** the latest `story_v3.bible` job by enqueue position whose input carries no
  `revision_approval_event_id` (a scoped revision round carries it — `BibleStepInput`,
  `S/contracts/v3_story.py:1043`). Its `detail` is the LAST attempt's findings when it failed
  (`jobs.outcome.detail`, `S/story_v3/bible.py:691`). The bible critic's findings are never a
  document (phase-B `bible.py:147`; `CriticReportV3.scope` is `episode` or `season`): Tab 2 renders
  no critic report that does not exist.
- **`blocked_jobs(db, job_ids) -> dict[UUID, BlockedJobView]`**: a thin plain read naming a blocked
  job's `job_type`, `episode_number`, `error_code` and `detail` — what a tab's blocked panel shows
  beside A5's wait. **The blocked state itself never comes from here or from `round.state`** (§4.5).
- **`last_gate_decision` (P5):** P3's `last_concept_decision` generalised to any gate — the
  latest DECIDED season-scope activation of one gate; Tab 3 reads "rejected" from it.
- **`BibleJobView.attempt` (P4):** the highest content attempt whose call the job has frozen
  (`a{A}` of its call ids) — known while the job runs, where `attempts` (the result's) is not yet.
- **Two thin reads P3 added (as built):** `wait_subjects(db, waits)` — what each of A5's waits
  names (its job by id, or the job of an operation alert through `provider_operations.job_id`, with
  the operation's kind and state), in the waits' own order; and `last_concept_decision(db, season_id)`
  — the latest DECIDED `SEASON_CONCEPT` activation (the same join and order as A4's
  `effective_approval`, which answers only an APPROVE): its action, reason and time.
- **A tampered row** raises out of the builder and the page renders its error block with the
  header intact (§5). **As built at the base (a B1 finding, recorded):** `StoryV3Store.read`
  answers the `Conflict` its docstring promises ("hash is invalid") only when the stored hash
  COLUMN mismatches a payload that is itself a valid sealed record; a payload that fails its own
  model raises pydantic's `ValidationError` from inside `read` (`store.py:82`). So every B6 page
  and endpoint that reads the store catches BOTH (`MicrodramaError` and `ValidationError`) and
  renders the same error block — a corrupt row is never a 500.

## 3.1 Where P0.5 landed (as built)

`carried_by` and the optional `accepted` reader live in `season_rules.py`; the two callers are
`season_critic.py` (`revalidate_stored`) and `season_join.py` (`revalidate_forward`, a lazy
reader per flagged episode). `plan_episode.py` carries `_critic_call_in_flight` (it replaces
`_critic_call_frozen`) and `_translation_only`; `propose.py` the `_TITLE_ORDINAL` rule for
`_TITLE_FIELDS` only.

---

## 4. The rows in A5's tab table (P2) — and the three denominators

Edits in `S/review/v3_progress.py`, each strictly additive:

1. **`_TAB_STAGE_JOBS` (`:171-193`)** rows "1"–"3" gain the story types beside A5's V1 types:
   "1" += `story_v3.propose`; "2" += `story_v3.bible`; "3" += `story_v3.plan_episode`.
2. **`unavailable_reason` (`:663-666`)** is `None` for tabs 1–3; tabs 4–10 and Launch keep theirs.
3. **`_primary_action` (`:693-745`)** — label and route for tabs 1–3 only (§4.4).
4. **`_waiting_items`'s `decide_route` (`:611-614`)** for `SEASON_CONCEPT` and `STORY_LOCK` → the
   tab's own page; every other gate keeps `/ui/v3/seasons/{id}/gates/{gate}`.
5. **The story denominators** — a helper module, `S/review/v3_story_progress.py`, called from
   `_progress_by_stage` (`:523-577`) for tabs "1"–"3" (§4.2).

**Not edited:** the rule order (`:641-661`), `_TAB_DONE_AT`, `_TAB_GATE`, `_TAB_LABELS`,
`_TAB_PHASE`, `_TRACK_OF_TAB` and every episode-tab path. `TabProgress` gains no field (it is a
registered contract).

### 4.1 When the story denominators apply

**When the scope has a V3 story intake** (the `intake` document at
`v3_story_record_id("intake", scope)` — written by `submit_v3_intake`, so every real V3 season has
one). A scope without one keeps A5's aggregate exactly: V1 job types behave as A5's tests pin
(A5's unit scenarios seed V3 seasons and V1 job types by raw inserts, with no story documents).
The intake is read through the store; a `Conflict` from it never fails the header: tabs 1–3 then
read an INDETERMINATE bar whose `basis` names the conflict (`required=0`, `progress_bp=None`).

### 4.2 The three denominators (fact 13's defaults, with two mechanisms pinned here)

**Order, never `created_at`.** "Latest attempt" is the latest by **enqueue position** —
`min(domain_events.global_position)` of the job's own events, the order the supports define
(`b3_support.jobs_in_enqueue_order :212`; the fake clock gives several jobs one instant).

**No fence filter on story units — the note overrules the brief's "at or after the fence" with this
reason:** A1 §6 bumps `content_revision` at the STORY LOCK approval, so a fence filter would blank
every pack the moment the gate locks and read 0/N on a locked tab. For a story unit the latest
attempt IS its current state: a re-plan or a retry of unit k is the newest job of work id k and
supersedes the old SUCCEEDED job by its position. V1 job types keep A5's fence rule untouched.

| Tab | `required` | `accepted` | `basis` says |
|---|---|---|---|
| 1 Script Maker | 1 | 1 when the latest `propose:<scope>` job SUCCEEDED | "1 proposal round: 1 of 1 done" / "0 of 1" |
| 2 Bible | 2 | the generation call and the critic call of the bible job's CURRENT attempt each settled `SUCCEEDED` (`llm_invocations.outcome`, call ids `story-v3-bible:{scope}:r{R}:g{G}:a{A}` and `…-critic:…a{A}`, `A` the highest attempt frozen) — **a job that FAILED or was CANCELLED accepted nothing (P4):** its calls settle as calls while a critic refuses the content; through the real handler the bar stood at 2 of 2 on a blocked tab | "2 calls of the bible job (generation, critic): n of 2 settled" |
| 3 Episodes | N — the intake's `requested_episode_count` (= the LOCK authority's count: the Approve callback refuses a proposal whose count differs, C-M15) | the episodes 1..N whose latest `plan:<scope>:<n>` job SUCCEEDED | "n of N episode packs planned — then season-critic checks" |

Consequences, each a test: after a LOCK Revise (round k SUCCEEDED, round k+1 QUEUED) Tab 1 reads
**0/1**; a bible repair attempt (a new `a{A}` frozen, not yet settled) returns Tab 2 to **0/2**; while
the season critic and the promotions run Tab 3 **holds N/N** (they are not units) and `basis` names
the phase; a finished proposal round paints nothing on tabs 2 and 3, a finished bible nothing on
Tab 1 (A5's `_tab_progress` `:447-466` still hands an unopened tab its "has not opened" reading).
A scope with no generation bible job on record reads Tab 2 as indeterminate (nothing invented).

### 4.3 The header's link rule (fact 11) and the stale view

- **Server side — `v3_base.html` line 26 only:** tabs 1–3 link to their OWN page in every
  state — whatever their action's route (a done Bible tab's action is `Next` to Tab 3, and its
  link is still the Bible page, where that `Next` stands); tabs 4–10 and Launch keep A5's rule
  (an enabled action to its route, a disabled one to Home `?tab=N` plus the selected episode).
- **Client side — `_POLL_JS.applyTab` (`v3_ui.py:97-104`) only:** the same rule, from a
  `STORY_PAGES` map beside `STORY_TABS` (the vector carries no page field — `TabVector` is a
  registered contract and gains none). No handler changes.
- **The stale view.** A tab page renders its body's status, reason and bar at GET time on the body
  element (`data-rendered-tab`, `data-rendered-status`, `data-rendered-reason`,
  `data-rendered-progress-bp`). When a poll sees the current tab's `status`, `status_reason` or
  `progress_bp` differ from the rendered ones, the page's stale banner (`#v3-stale-view`, in B6's
  tab templates — `v3_base.html` has one editable line) says so with a reload link; equal again, it
  hides. **The script never reloads the page by itself** — a half-written note must never be lost.
  `applyTab` keeps covering every header element it covered (S2): the body's staleness is declared,
  never implied fresh.

### 4.4 The one primary action per tab (fact 14, N18)

| Tab | Gate open | Otherwise |
|---|---|---|
| 1, 3 | `Decide <label>` → the tab's own page (enabled) | A5's disabled `Next`, its route the tab's own page, A5's reason by status |
| 2 | never (no gate) | stage done: `Next` ENABLED → Tab 3's page; otherwise A5's disabled `Next` → Tab 2's page |

`TabPrimaryAction` is one object per vector — structural. A5's pin of the open gate's route as
`/gates/…` for tab 3 (`X/unit/review/test_v3_tab_vector.py:852-855`) keeps tabs 4, 10 and launch and
names tabs 1 and 3's pages.

### 4.5 One status source

Every tab page calls `projection.season_view(principal, season_id)` first — `require_human_owner`,
the owner probe and the `v3` workflow check (`v3_progress.py:216-246`) — and renders its body FOR
that tab's vector status. The blocked state comes from A5's waits (a `BLOCKED_RECONCILE`,
`BLOCKED_FAILED` or `CANCELLED` row), never from `round.state` (B5's pending item 26: a round
blocked on a FAILED or CANCELLED member reads `idle` there). B6 writes no second status rule; a tab
body never contradicts its header.

---

## 5. The tabs, state by state — what each page renders for its status (§10; master §3.2)

| Status | Tab 1 `/script` | Tab 2 `/bible` | Tab 3 `/episode-builder` |
|---|---|---|---|
| **empty** | no season: the intake page `/ui/v3/seasons/new` — Mode B, Mode A disabled with B2's reason, one action (Submit); a season whose round is not written: "round 1 is queued" with the intake | "the bible is not written yet" | no pack: episodes `1..N` listed `missing` |
| **loading** | A5's reading: a server render; the poll, its endpoint and its failure banner on the page | the same | the same |
| **running** | the round's job; the bar is the tab's own `TabProgress` | "generation, then the critic": 0/2, 1/2, 2/2 | the round view (state, origin, members, blast radius) and `n/N` |
| **waiting for you** | the round's 2–3 proposals, every master §4.1 field, the LOCK gate buttons: Approve (one per proposal), Revise (notes), Reject | never (no gate) | the STORY LOCK screen (§5.1) and the gate buttons |
| **waiting for quota** | the wait's kind and its `retry_at` (`effective_at`) | the same | the same |
| **blocked** | the wait (failed or reconcile), what failed — type, episode, error, the last attempt's findings — and the action: `BLOCKED_FAILED` → A5's Retry form; `BLOCKED_RECONCILE` → the link to Recovery; `CANCELLED` → its cause and the words that it has no Retry | the same, with the LAST attempt's findings | the same |
| **error** | the error block — a refused read or a refused POST, the header intact | the same | the same |
| **done / locked** | locked: the approved proposal, no gate form | done: the bible, read-only, and `Next` | locked: the bound story, read-only |

- **Blocked and quota panels** list A5's `view.waits` rows of the planning track by kind; a
  `BLOCKED_FAILED` wait names a job that "has no validated successful replacement" (the `track_waits`
  view), so its Retry is A5's `POST /ui/v3/seasons/{id}/recovery/retry` with the failed job's id
  (`v3_ui.py:506-545`; a second click finds the existing replacement). B6 adds no retry route and
  dispatches no work (S7).
- **The error block** is V1 `base.html`'s own (`data-testid="error"`): a handler hands
  `error={"code", "message"}` to `render`, as A5's refusals do (`v3_ui.py:450-453`).
- **A read that cannot be made** (a tampered story row → the store's `Conflict`; a service the
  composition lacks) renders the tab's error block or a visible `NOT_AVAILABLE` notice — never a
  500, never half a page.

**Pinned for every tab page while building P3 (as built):**

- **The progress `basis` is rendered in the tab's own body** (`data-progress-basis`, in the shared
  body macro): A5's shell templates render no tab `basis`, and fact 13 asks that every tab's basis
  state its denominator in the operator's words. `v3_base.html` is not touched for it.
- **One `data-primary-action` element on every tab page, in every state**: the gate panel's heading
  while the gate is open and the records read; otherwise a DISABLED `Next` button with A5's reason
  beside it (`data-primary-next`). A page whose records cannot be read offers neither a gate form
  nor an enabled action.
- **Each form carries its OWN page-minted idempotency key** (one per form, not one per page):
  idempotency is keyed per command, and two forms are two commands.
- **A quota wait's `retry_at` is shown in UTC, to the minute** (`%Y-%m-%d %H:%M`), from the wait's
  `effective_at`.
- **An operation alert's job is resolved, not guessed**: a `BLOCKED_RECONCILE` row keyed on an
  operation (`job_id` NULL) names the operation's kind and state and its job, read through
  `provider_operations.job_id` (`wait_subjects`).
- **The waits a tab lists are its track's** (`track == "planning"`), as A5's vector lists them — a
  tab never derives a wait of its own.
- **An open provider operation of a LIVE job is a call in flight — not a wait (v0.1.10: the fix
  round, review finding 9; B-T12 a, "running n%").** A5's own wait read (`_wait_rows`,
  `S/review/v3_progress.py` — a listed row since v0.1.10, §14) leaves the `operation_unresolved`
  row out while its job is QUEUED, RUNNING or WAITING_EXTERNAL and its operation reads
  `PENDING_SUBMIT`, `SUBMITTED` or `RUNNING`: the header keeps A5's `running` (its own reason:
  "work is in flight"), the bar reads its n/N, the body is the running one, and no blocked panel
  is rendered. The row returns the moment either side changes — the operation settles or reads
  `UNKNOWN`, or the job is no longer live (failed, cancelled, deferred, needing reconciliation) —
  and is then a wait with its action. One `in-flight` row a page can still hold, a call in flight
  under a job the runtime has DEFERRED (`RETRY_WAIT`), is named in its own panel
  (`data-waits-panel="in-flight"`) — never under "what stopped": it says the work is running,
  offers nothing, never "needs reconciliation". A `BLOCKED_RECONCILE` whose job is not live (it
  needs reconciliation, or its operation reads `UNKNOWN`) keeps the link to Recovery. The
  classification is one pure function of A5's wait (`kind`, `cause`) and of what the wait names
  (the job's status, the operation's state).
- **A stored intake that fails its own model is every story tab's error block (v0.1.10: review
  finding 8).** pydantic's `ValidationError` escapes B1's `read`; the story denominators' read
  catches it beside the store's `Conflict` (the bar is indeterminate, its basis names
  `SCHEMA_INVALID`), and Tab 2's body reads the intake too, so tabs 1–3 answer the page — the
  error block inside the intact shell — where the base answered a JSON 422.

### 5.0b Tab 2 as built (P4) — the body state and the job's standing

`bible_state` (`S/review/v3_story_ui.py`), from A5's status and the record: `unreadable` (the bible
record cannot be read → the error block); `blocked` and `waiting-for-quota` (A5's status → the
panels); `done` (a bible stands on record — shown read-only whatever else runs); `empty` (no bible
job on record); otherwise `writing`. While no bible stands the body says "The bible is not written
yet" and where the job is (`bible_standing`, from A5's own settled-call count and the job's highest
frozen attempt — `BibleJobView.attempt`): the generation call has not settled; the draft is generated
and the critic pass is checking it; this is attempt k, an earlier attempt's critic found a CRITICAL;
or the job failed on attempt k. Tab 2 has no gate and no form of its own: its one action is the `Next`
link (enabled once the stage is done — a GET to Tab 3's page), or a disabled `Next` with its reason.
The cast table is driven by the EFFECTIVE tier table (`tiers[]`), each member standing beside its row
by its key. The character record carries no name (only its key — names live in the proposal's cast
briefs); the page shows keys and invents none.

### 5.0a Tab 1 as built (P3) — the body state and how it is read

The body state (`data-script-state`) is derived in ONE pure function from A5's status and the
records — `script_state` (`S/review/v3_story_ui.py`) — in this order:

| `data-script-state` | When | What the body carries |
|---|---|---|
| `unreadable` | a story record cannot be read (the store's `Conflict`, or a payload that fails its model) | the shell's error block (the code and message); no gate form |
| `empty` | no story intake on record (a V3 season the Script Maker did not create) | "no season idea on record" |
| `blocked` | A5's status is `blocked` | the blocked panel (S6) |
| `waiting-for-quota` | A5's status is `waiting_for_quota` | the quota panel with the retry time |
| `waiting` | the season-scope `SEASON_CONCEPT` activation is open (A5's own waiting item) | the round, every proposal, the gate forms |
| `locked` | A5's status is `locked` | the round read-only, the approved proposal marked (`data-approved="true"`, exactly once) |
| `rejected` | the LATEST decided `SEASON_CONCEPT` activation is a REJECT (`last_concept_decision`) | the rejected round read-only, "Revise later" (the reopen form), a link to a new season |
| `queued` | no round is written yet | "Round k+1 is queued" |
| `running` | a round stands and a later one is queued (after a Revise) | "Round k+1 is queued", the standing round folded away |
| `proposed` | a round stands, no gate is open and nothing was decided | the round read-only |

"Rejected" is read from the decision event, never from the planning state (L20): PROPOSED alone
does not say whether the gate is open, was rejected, or is between rounds.

**The decision block** every gate form carries comes from A5's vector as it rendered the page: the
open item's `activation_id` and `binding_sha256`, `view.scope_revision` and `view.content_revision`.
A1's three-way comparison stays the authority — a form rendered from a page that is no longer
current is refused there (L39).

### 5.1 The STORY LOCK screen (R-3.5) — `StoryLockView` as it stands at the base

The body renders B5's model (`S/story_v3/story_lock_view.py:240`) and adds no field of its own: the
bible (its sections); every episode's outline — `title_th`, `title_en`, `synopsis`, `scenes[]`,
`cliffhanger`, `reveals[]` — **with its `version_status`** (`current` / `superseded` / `re_planning` /
`missing`; C-M5); the season findings and the per-episode findings — **MAJOR and MINOR shown,
CRITICAL marked**; `invalid_dependents` and `impact_preview` (the cascade preview); the demand counts
(`by_kind`, `characters_by_tier`, `total`); the tier table (`tiers[]`); the seam's threads with their
derived status; the round and its blast radius; `cost_forecast` and `image_volume_projection` as
`NOT_AVAILABLE` (C's). `episode_count` is `None` before the intake resolves it → the episode list is
empty with the words "not known yet".

**How a disabled Approve renders (PB-11; §9).** Approve and Reject post to A1's form in P5 and to
B6's endpoint from P6; the Revise control lands in P6.

**Tab 3 as built (P5).** `story_state` (`S/review/v3_story_ui.py`) names the body from A5's status
and B5's model: `unavailable` (the composition holds no story service — a visible `NOT_AVAILABLE`
notice, no gate form); `unreadable` (a record cannot be read — the error block); `blocked` and
`waiting-for-quota` (A5's status — the panels); `locked` (`STORY_LOCKED` — the bound story
read-only); `gate` (B5's `activation` and `decision` stand and `handler_available` is true — the
gate buttons); `no-handler` (they stand but this composition registers no handler — said in words,
no gate form); `rejected` (the latest STORY LOCK decision is a REJECT — "Revise later"); `running`;
`idle`. Whatever the state, the story's own sections render whenever the model reads: the round and
its blast radius, every episode with its version status, the findings, the cascade preview, the
demand counts, the tier table, the seam, the bible, and step 4's two numbers as `NOT_AVAILABLE`.
The Approve button is `disabled` exactly when B5's `approve_blockers` stands non-empty, and every
line is listed beside it (`data-approve-blocker`); CRITICAL findings carry `data-critical="true"`.
The gate forms carry B5's prepared `decision` fields (its own `decision_revision` and
`content_revision`, not A5's vector) — A1's three-way comparison stays the authority. Templates:
`v3_story.html` and the macros `_v3_story_parts.html` (`round`, `episodes`, `findings`, `cascade`,
`demands`, `tiers`, `seam`, `bible`, `step_four`, `gate`).

**The production app as of P7 (NR-2 A, wired — §8):** it composes `StoryV3Service`, so its Tab 3
serves B5's read model — the STORY LOCK gate and its forms — as the staging app does;
`test_the_production_app_shows_what_it_cannot_do` reads the wired app first, then the same app over
components whose services lack the story service: `unavailable`, a visible `NOT_AVAILABLE` notice, no
gate form, tabs 1–2 rendering; a staging world without the service answers the same.

**Two states of Tab 3 the P5 file does not reach, proved in P7** (`X/integration/v3/test_b6_end_to_end.py`):
`test_tab_3_shows_a_quota_wait_with_its_retry_at` — a Revise posted from the page enqueues episode 5's
re-plan, the gateway refuses its architect call for `QUOTA_5H` (the call is submitted, re-scripted
`REFUSED` with a `retry_at_ms`, and the next cycle's poll parks the job `RETRY_WAIT`); the tab reads
`waiting_for_quota` / `waiting-for-quota`, the wait row names `story_v3.plan_episode`, episode 5 and the
retry time, and offers no gate form.
`test_tab_3_renders_the_error_block_for_a_refused_read[wrong-hash|model-invalid]` — the scope's BIBLE record tampered (B5's view reads it through the sealed store): the
page answers 200 with the error block (`CONFLICT` / `SCHEMA_INVALID`), the header still
`waiting_for_you`, `data-story-state="unreadable"`, no gate form.

### 5.2 The intake page

Mode B's fields; Mode A **disabled with B2's reason** (`v3_api.py:78-80`: "disabled: trend research
is not available in the pilot; bring a one-line original title idea instead"); one action (Submit).
**It has no season, so it extends V1's `base.html` alone** — A5's shell (the tabs, the poll) needs a
season. The shell's header keeps its sign-out form: that is every page's chrome, never the tab's
action (the page's ONE action is its Submit — one form of its own). A composition without the story
service shows a visible `NOT_AVAILABLE` notice and no form (the route the form posts to is not
served there).
**A field is shown only if the route it posts to carries it:** in P3 the form posts to B2's
`POST /ui/v3/intake`, which takes no hint — the two hint fields appear in P6. After a Reject the tab
offers "Revise later" and a link to a new season (OB-14: a fresh idea is a new `submit_v3_intake`).
The V3 Home's empty state gains a "New season" link (one listed row in `v3_home.html`).

## 6. Templates (all new, under `S/review/templates/`; V1 files never edited)

`v3_intake.html` (P3), `v3_script.html` (P3), `v3_bible.html` (P4), `v3_story.html` (P5) and the
includes `_v3_tab_macros.html` (the body element with its `data-rendered-*` attributes and the stale
banner), `_v3_story_waits.html` (the quota and blocked panels). Each extends `v3_base.html` and
fills `v3_content` (`v3_base.html:45`); the header, the poll and the stage notes are A5's.

- **Autoescape** is on (`render.py:42-48`): the `safe` filter is used nowhere, there is no inline
  `<script>`, no `onclick` attribute; the poll stays A5's asset (`/ui/v3/progress.js`).
- **Anchors a test reads:** `data-tab-page`, `data-rendered-*`, `data-primary-action` (exactly one
  element per page — N5), `data-gate-action` (`approve`, `revise`, `reject`, `reopen`),
  `data-gate-form`, `data-proposal-slot`, `data-proposal-id`, `data-approved`, `data-version-status`,
  `data-finding-severity`, `data-wait-kind`, `data-waits-panel` (`quota`, `blocked`),
  `data-wait-action` (`retry`, `recovery`, `none`), `data-retry-form`, `data-recovery-link`,
  `data-job-detail`, `data-progress-basis`, `data-script-state` (Tab 1's body state, §5.0a),
  `data-intake-page`, `data-intake-form`, `data-notice="not-available"`.
- **The shared body macro** `_v3_tab_macros.html::tab_body` is called with `{% call %}` WITHOUT a
  signature: a `{% call(tab) … %}` names the macro's `caller(…)` arguments, it does not pass the
  page's own `tab` in (the first build read an undefined `tab` that way).

## 7. The forms — what each posts, and the pure assembly (P6)

| Form | Tab | Fields | P3 / P5 post to | P6 posts to | The service call |
|---|---|---|---|---|---|
| Submit | new | `mode`, `idea_line`, `requested_episode_count`, `idempotency_key`; from P6 `genre_hints`, `tone_hints` | `POST /ui/v3/intake` (B2's; P3–P5) | `POST /ui/v3/seasons/new` | `story_v3.submit_v3_intake` |
| Approve | 1 | the decision block, `target_kind=proposal` + `target_id` | A1's form | `…/story/decision` | `v3_decision.decide` |
| Revise | 1 | the decision block, one note (`note_key`, `note_body`); from P6 optional proposal targets | A1's form | `…/story/decision` | `decide` |
| Reject | 1 | the decision block, `reason` | A1's form | `…/story/decision` | `decide` |
| Revise later | 1, 3 | `gate`, `expected_revision`, `idempotency_key` | the reopen form (`v3_api.py:320`) | `…/story/reopen` | `story_v3.reopen_v3_gate` |
| Approve, Reject | 3 | the decision block (no target) | A1's form | `…/story/decision` | `decide` |
| Revise | 3 | the decision block; `note_episode_<n>`, `note_section_<path>`, `note_seam` (text areas); `tier_<key>` (a select) | — (not rendered until P6) | `…/story/decision` | `decide` |
| Revise these too | 3 | the decision block; `too_episode_<n>` per `invalid_dependents` episode | — | `…/story/decision` | `decide` |
| Retry | 1–3 | `job_id` | A5's `/recovery/retry` — unchanged in P6 | — | `jobs.retry_failed` |

"The decision block" = `gate`, `action`, `activation_id`, `expected_revision`,
`expected_content_revision`, `binding_sha256`, `idempotency_key` — on Tab 1 from A5's vector (the
open `SEASON_CONCEPT` item's `activation_id` and `binding_sha256`, `view.scope_revision`,
`view.content_revision`); on Tab 3 from B5's `decision` block (it is not a command by itself).

**Rules every form and endpoint keep**

1. **CSRF** (fact 9): every form carries `<input type="hidden" name="csrf_token">`; the session
   dependency refuses a tokenless POST before any write.
2. **Owner scope** (fact 18): `require_human_owner`, then A5's `_scope_check`, before a field's
   meaning is read. A foreign or missing season is `404`; an anonymous browser is sent to login.
3. **Idempotency** (fact 20): every form that mints a command carries a hidden `idempotency_key`
   minted ONCE per page render (`review/forms.py:44`), so a double-click, a refresh or a replay
   writes once and shows the post-command page (the service replays the stored response).
4. **Typed commands** (L11): the endpoint builds `V3DecisionCommand.model_validate` exactly as A1's
   own form does (`v3_api.py:198`); the field → note → target assembly is a pure function
   (`S/review/v3_story_forms.py`); no hand-built dict reaches a service untyped.
5. **No input dropped silently** (N2, F5): an empty field is no input; a field that carries only
   whitespace is REFUSED BY NAME (the text kept on the re-rendered page); a Revise with no note is
   refused before anything is posted; a refused POST re-renders the error AND the submitted values.
6. **A target is never taken from the form** (L14, L19): each field's unit is resolved from the
   activation's own `binding_units` by the field's identity (the episode number, the section path,
   the character key) — never by position; a field naming no unit is refused by name.
7. **Note keys derive from the unit** (`episode-<n>`, `section-<path>`, `seam`, `tier-<key>`): two
   fields can never mint one key. The composed service refuses a duplicate key anyway
   (`B2DecisionService.decide`, `lock_gate.py:328-341`) and the page shows that refusal.
8. **A tier select** offers `requested_tier_values` less the key's current tier, and no unpromoted
   extras role (fact 27); its note's body is the bare tier value. A forged value is refused by B5's
   `apply_tier_update` and the tab shows the refusal.
9. **"Revise these too" is its own form**, one note per `invalid_dependents` episode, each text area
   pre-filled with a visible default sentence the operator may edit — nothing is invented
   server-side and a note typed elsewhere can never be left behind.
10. **"Revise these too" is refused for any other episode** (v0.1.10: review finding 6; N4). The
    endpoint hands the server's `invalid_dependents` to the assembly (`story_notes(…, too_episodes=…)`);
    a `too_episode_*` field for a bound episode that is not one of them is refused BY NAME before
    anything reaches the service — it is the field of a form this gate's page does not offer. (The pure assembly, called with no list, leaves the field to its bound
    unit, as P6's unit cases pin.)
11. **A LOCK form's proposals are the round its ACTIVATION opened over** (v0.1.10: review
    finding 5). `activation_proposals` (`S/review/v3_story_views.py`) reads the activation's
    `binding_sha256` and returns the proposals of the ONE version of the round record it hashes —
    open or decided. The latest round is the fallback only when the activation is not on record.
    So a recorded Revise that ticks a proposal replays its stored success after the next round
    stands (it was refused 422 against the latest round before the service could replay it).
12. **A refused POST whose gate is gone keeps the draft** (v0.1.10: review finding 4; ruling F5).
    When the page its refusal re-renders has no gate form left (the gate closed in another
    window: rejected, locked, running), every typed field is kept in its own block
    (`data-unsent-draft`; `unsent_draft` in `S/review/v3_story_ui.py`, `unsent_draft` in
    `_v3_tab_macros.html`), each with the label its form gave it, escaped as text.

**Success** answers `303` to the tab (post/redirect/get). **A refusal** re-renders the tab with
`error={"code", "message"}` and the submitted values, naming what was refused — the note keys, the
blockers, both budget numbers (A2's attach refusal names its two numbers; the message is shown
whole).

**Pinned while building P6 (as built):**

- **The field grammar** (`S/review/v3_story_forms.py` — the templates take their field names from
  the same functions, so no hand-typed name can drift): the STORY LOCK Revise form carries
  `note_episode_<n>` (one text area per episode the binding names), `note_section_<path>` (per
  free-text section), `note_seam`, and `tier_<key>` (a select: `""` = keep, else the bare tier);
  "Revise these too" carries `too_episode_<n>` (key `too-episode-<n>`). Tab 1's Revise carries
  `note_key`, `note_body` and a tick-box group `note_targets` (the proposals the note applies to —
  each resolved by id from the round the server holds; none ticked = a note for the whole round).
  The intake carries `genre_hints` and `tone_hints`: one hint per line or between commas, at most
  eight each (the contract's cap); a blank token is no input (a list field's separators make
  them — the one place blank and whitespace-only are not told apart).
- **What the assembly refuses BY NAME, before anything reaches a service** (`FormRefused`, a
  `SCHEMA_INVALID` whose details name the fields): a note of only whitespace; a field naming no
  unit of the binding; a field posted more than once (a tick-box group excepted); a note on a
  non-Revise or a reason on a non-Reject (never dropped silently); a Revise with no note; an
  incomplete decision block; a non-number; a gate other than the two; more than eight hints; an
  idempotency key missing on a reopen. **What the assembly cannot see, the SERVICE refuses with
  its own code and message** (L43): the tier a character already has, an unpromoted extras role
  (B5's `apply_tier_update`), a duplicate note key (two spellings of one episode — `note_episode_5`
  and `note_episode_05` — do mint one key; the service's refusal is the one shown), a stale
  revision, an Approve at an open CRITICAL (`GATE_NOT_READY`).
- **A refused POST answers the page, at the error's own HTTP status** (`MicrodramaError.http_status`;
  A5 note §9: "error: `error` block re-render (4xx/5xx)") — never a JSON body: the tab (or the
  intake page) re-rendered over the records AS THEY STAND NOW (read again, so the gate is still
  offered over the current activation), the error block (the service's message whole; a list in the
  error's details follows it, every line — the Approve callback's blockers, the duplicated keys,
  the refused fields) and every typed value handed back in its field, escaped.
- **The tier selects offered** (`offered_tiers`): one per `TIER` unit of the binding EXCEPT an
  unpromoted extras role (its row in `tiers[]` reads `role_kind="EXTRAS_ROLE"`, `source="bible"`;
  a promoted one reads `source="profile"`) — it has no tier to edit, so it is not offered, and a
  forged one is refused by B5's code and shown. Each offers `requested_tier_values` less the key's
  current tier.
- **"Revise these too"** is rendered when `invalid_dependents` stands non-empty, each text area
  pre-filled with `too_default(n)` — a visible sentence the operator may edit; on a refusal the
  typed text comes back, not the default.
- **One idempotency key per form**, minted at each page render (`approve`, `revise`, `too`,
  `reject`, `reopen`): a replay of a recorded POST answers the same 303 and writes nothing.
- **What a tab reads while a Revise round runs** (as built; B5's chain, phase-B §16 — order is
  the continuity mechanism): the decision enqueues the FIRST member only and each member's
  completion enqueues the next. So the packs bar never drops by the number of noted episodes:
  it reads N−1 from the Revise until the last re-planned pack stands, and N/N again then (§4.2:
  a pack is accepted when its LATEST attempt SUCCEEDED; the critic and the promotions are not
  units). The episode being re-planned reads `re_planning`, the rest `current` (B5's model);
  the round view is where every member of the round is listed (C-M2). Tab 1 reads the same
  way across proposal rounds (0 of 1 until round k+1 stands).
- **A name that reaches an endpoint twice** (one body, one field name twice — a dict cannot
  say it; a browser can) is the assembly's "posted more than once": refused by name before
  anything reaches a service. A session without a CSRF token is refused by core's own
  dependency at **403** (`UNAUTHORIZED`; `test_core_api`), an anonymous browser at a POST is
  sent to the login page (303) — both A5's and core's, none of B6's.

---

## 8. The three apps — one function wires them all

| App | How it is built | What it serves after B6 |
|---|---|---|
| the `build_services` composition | `build_components(build_services(...))` — A5's own tests' way (`test_ui_shell.py:208-214`) | every B6 page and form route |
| the staging app | `serve._build_app(world)` (`S/api/serve.py:60-86`, unedited: it already calls `build_components`) | the same |
| the production app | `create_app(production_components(world))` | from P7 (NR-2 A): the same — `ProductionWorld` gains `story_v3`, built in `build_production_world` exactly as `compose.py:167-175` builds it (the SAME `gate_registry` the decision service holds, so the reopen's guard (g) and `handler_available` cannot drift) and passed by one row of its `services` property |

- **NR-2 (A), the listed row:** `S/pipeline/production.py` — the `story_v3` field of
  `ProductionWorld` (`:351-376`), its construction beside `v3_decision` (`:538-546`) and
  `story_v3=self.story_v3` in `services` (`:383-398`). Composition only: no transaction, no
  migration; B2's recorded gap and B5's finding 14 close at once. `ABSENT_CAPABILITIES` names the
  V1 legacy `story`/`script_maker`/`intake` — not the V3 story service — and is unedited.
- **A composition without the service** (`story_v3=None`) still gets B6's router: Tab 3's page, the
  intake form and the reopen forms show a visible `NOT_AVAILABLE` notice; Tabs 1 and 2 render (their
  read models need only B1's store over `services.db`); a decision works — as built in the fix
  round (v0.1.10, review finding 7): a SEASON_CONCEPT decision needs the decision service
  alone, so Tab 1's LOCK forms WORK wherever they are offered; the story service is required
  only for the STORY_LOCK gate's fields, which such a page does not offer. Tested through
  `dataclasses.replace(world, story_v3=None)`.
- **Every page degrades visibly** when a read model is unavailable (§5): the owner probe, the
  workflow check and the store's `Conflict` all end in the page's error block, the header intact.
- **As built (P7):** `ProductionWorld.story_v3: Any` (`S/pipeline/production.py`, beside
  `v3_amendments`), built in `build_production_world` right after `v3_amendments` — `StoryV3Service(db, clock, ids, idempotency, tracks=tracks, jobs=jobs, gate_registry=gate_registry)`, the SAME local registry
  `v3_decision` was built with — and `story_v3=self.story_v3`, one row of `services`. The import is
  module-level (`story_v3.commands`, sorted among the other `story_v3` imports). +22 lines, no other
  change; `serve.py` unedited. Proved by `test_each_app_serves_every_b6_route[production]` (red on the
  unwired tree) and by P5's `test_the_production_app_shows_what_it_cannot_do`, rewritten over the wired
  app; the degradation is the production app's own components over
  `dataclasses.replace(production.services, story_v3=None)` (a `SimpleNamespace` world for
  `production_components`) and the staging world `dataclasses.replace(world, story_v3=None)`.
- **As built (the fix round, v0.1.10 — review findings 1 and 2; the pending item of v0.1.9 is
  closed):** `build_production_world` registers B2's prompts (`register_b2_prompts(db)`, beside
  B3's, B4's and B5's — the round-1 job its own intake queues is pinned on that prompt) and, after
  the gate, binds the five story replacement factories
  (`bind_{proposal,bible,profile,plan,critic}_replacement(db, jobs)`) on the `JobService` its
  world holds — so the Retry its app posts is each package's own replacement (a fresh generation
  identity; the failed job's `causation_id` kept), exactly as the staging compositions and the
  first composition bind them. Composition only; no transaction, no migration.
- **Still open — NEEDS RULING (§15): the production composition's WORKER declares no story
  handler.** `ProductionWorld.handlers` is empty by A6c's design ("empty until C/D/F",
  `S/api/worker.py`), so in a production-only deployment the intake and a reopen ENQUEUE story
  jobs that no worker claims (review finding 1's first half). Composing them is a LIVE story lane
  — an `LlmStep` over the real gateway and a comparator corpus — which is phase G's completion of
  the production composition (phase-G §3.1), a paid path outside B6. Recorded in the code beside
  the `story_v3` row and in the report; the staging stack (the only deployment) is not affected:
  its worker runs the story handlers.

## 9. How a disabled Approve renders (an open CRITICAL; PB-11)

The Approve button is `disabled`; **every line of `approve_blockers[]`** is shown beside it (B5's
preview `[b5-50]` — the callback stays the authority); the CRITICAL findings are marked in the
findings list and the cascade preview names its episodes (`impact_preview`, `invalid_dependents`);
Revise and Reject stay enabled; the page says the budget attach is checked at Approve and never
before. The same page is what a forged Approve returns (N4): the callback's `GateNotReady` with its
`blockers` is re-rendered with the error and the header intact.

**Disabled server-side too, everywhere (N4):** Mode A (B2's service, before any write — and B6's
endpoint refuses it the same way); Approve at an open CRITICAL (the Approve callback); a tier (the
current one, an unpromoted extras role — B5's `apply_tier_update`); a gate form with no open
activation is not rendered and its stale POST is refused by A1's three-way comparison; a Revise
with no note (refused by B6 before posting and by the command model).

## 10. P0.5 — the carry-over fix sites (red-then-green; the smallest diff that meets each sentence)

B4's three (`chains/b4/CHECK.md`, NO-GO; cards #566–#568) and B5's four (`chains/b5/CHECK.md`,
NO-GO; #570–#573). Tests: `X/integration/v3/test_b4_carry_over.py`,
`X/unit/pipeline/test_b4_carry_over_pure.py`, `X/integration/v3/test_b5_carry_over.py`.

| # | Site at the base | The fix |
|---|---|---|
| B4-1 the critic submits after its switch is off | `S/story_v3/plan_episode.py:416-418` (`_critic_call_frozen :234-245`) | "Frozen AND accepted" replaces "ever frozen": the call is driven only when the gateway is on record as holding it (`pipeline.handlers.gateway_holds_call`, `:111` — the recorded accept, B4's fix round). A call frozen and never accepted (a connect failure leaves it `NOT_FOUND` / `TRANSPORT_NOT_SENT` — A0's own settlement, `llm/step.py:1102-1114`) is skipped: the job completes as an off-switch dispatch does, no new flag, no new write, and no recovery pass submits it (the reconciler reconstructs an accepted call only) |
| B4-2 a whitespace-only ZH line rewrites the episode | `plan_episode.py:471-472` (`architect = None`); `episode_critic.py:357-372` | The loop KEEPS `architect` when every blocking finding is a line-text finding whose only missing field is `text_zh` (the target path is exactly `…].text_zh`): a second translation call on the same architect result, one repair round consumed. Any other blocking finding still discards it. **Recorded:** B4's assembly takes the pack's `text_en` from the TRANSLATOR (`episode_assembly._translated :801-839`) — EN is translation-side in the data flow; by the brief's requirement a whitespace-only TH or EN line still stays the architect's (a full rewrite) |
| B4-3 "Proposal I" / "Proposal 2" | `S/story_v3/propose.py:168-182` (`_substance`), `:195-204` | In the TITLE's comparison shape (`title_th`, `title_en`) a standalone ordinal token — Arabic 1–3 or a Thai digit by value — is slot decoration and set aside like the Roman numeral; the body's digits are untouched |
| B5-1 a wardrobe effect survives its day-boundary change | `S/story_v3/season_rules.py:371-400` | An effect is SPENT by the change it names even when that change was lawful across a story-day boundary (its own docstring: one effect, one change — the next change into the outfit it names) |
| B5-2 the prop demand drops `state_key` + holder | `S/story_v3/demand_list.py:278` | **NEEDS RULING — not built.** `LogicalDemandV3` (`S/contracts/v3_story.py:763`) and `DemandUsageV3` (`:752`) carry no field for a prop's states or holders; B5's proposed option (A) is an additive optional `prop_states` on the PROP demand — B1's record, a regenerated schema, a pin that flips. B6 may not touch `S/contracts/`. The red test stands on `wip/b5-fix1-red` (`975cc8d`) |
| B5-3 a tier-only Revise escalates a pre-existing MAJOR | `season_rules.py:746-754` (`revalidate_stored`), `_failing_inputs :638-671`, `_invalid_dependents :674-700`; the caller `season_critic.py:538-549` | A continuity-dependent finding the pack's OWN stored critic report already carries (same rule, same evidence) pre-exists the round — the pack was planned on that input and passed — so it is no invalidation: it stays the MAJOR the re-check shows. A finding the stored report does not carry is NEW (the input moved under the pack) and is reported as before. An optional `accepted` callable, threaded through the pure functions; their default behaviour is unchanged. The same reader is wired at `revalidate_forward`'s one production caller (`season_join.py:429`, the automatic round's stopping decision), which read a pre-existing MAJOR the same way |
| B5-4 the seam comparison refuses a valid stored seam | `S/story_v3/bible_revision.py:279` | The returned seam is "unchanged" when it RENDERS as the current one (`prompts_b4._seam_text` — the very text the prompt shows the model): a multiline constraint and two single-line ones render identically (`prompts_b3._value_lines :289`), so the two-item form is no change. The stored form stands; nothing of the output is taken |

**Controls, unedited:** `test_v3_episode_critic_switch.py::test_a_critic_call_in_flight_is_settled_when_the_switch_is_turned_off`;
`test_b3_carry_over.py::test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result`;
`test_v3_episode_critic.py::test_a_whitespace_only_text_is_a_missing_text`;
`test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted`;
`test_b2_carry_over_pure.py::test_an_optional_roman_ordinal_never_makes_one_story_two_options`;
`test_b2_carry_over.py::test_an_untitled_twin_of_a_roman_titled_proposal_is_refused_as_one_story`;
`test_v3_season_rules.py::test_each_wardrobe_change_effect_authorizes_one_change_never_a_later_one`;
`test_v3_revise_round.py::test_an_unresolved_invalid_dependent_stays_reported_through_an_unrelated_revise`
(a NEW prop mismatch stays a CRITICAL `continuity-dependent` — the reason a plain severity filter is
wrong); B4's meaning-digit cases and two titles that differ by a word.

**Two things P0.5 found while building, recorded here:**

- **A control's DRIVER changes; its assertions do not (a deviation from "unedited").**
  `test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted`
  scripts a fresh ARCHITECT call for each of its three attempts — exactly the second architect
  call the requirement removes — so with the fix its driver reached a translation invocation
  the handler never makes (`KeyError` at its `settle_call`). The driver now scripts the call the
  fixed handler makes — a fresh TRANSLATION on architect attempt 1,
  `translation_invocation(season, 1, 1, attempt)` — and the architect once. Every assertion of
  that test is byte-identical: FAILED /
  `EPISODE_INVALID`, the detail names rule 4 at `episode.lines[3].text_zh`, nothing written.
- **A base fact outside B6's rows (F-1, a finding for the orchestrator): an in-flight provider
  operation of a LIVE job projects `BLOCKED_RECONCILE` / `operation_unresolved`.** Migration
  0031's `track_waits` view (`migrations/0031_v3_job_workscope.sql:124-129`) has no job-liveness
  condition on its operation branch, `core.v3_tracks.track_waits` adds none, and A5's rule order
  puts `blocked` first. Read through A5's own vector at the base: a plan job QUEUED reads
  `running`; the same job with its architect call in flight (`WAITING_EXTERNAL`, operation
  `SUBMITTED`) reads **`blocked`** with the wait
  `('planning', 'BLOCKED_RECONCILE', 'operation_unresolved')`. So with a real gateway §10's
  `running n%` shows only while a stage's jobs sit queued between calls, and during every call the
  tab reads ⚠. The fix is a `CREATE OR REPLACE VIEW` (a migration — B6 owns none) or a condition
  in A5's `_wait_rows` (not a listed
  row): NEEDS RULING. **B6's handling:** the tab body renders FOR the header's status (§4.5) —
  at `blocked` it names the operation's job (type, episode, the operation's state) beside the
  link to Recovery, so the ⚠ is explained, never a bare "blocked"; B6's own "running" cases take
  the state where the base truly reads it (a job queued, no call in flight) and say so.
  **Resolved in the fix round (v0.1.10):** the Codex review made it BLOCKING (finding 9 — a
  blocked warning and a "what stopped" panel while the provider does the work), so the option
  this note named is built: the liveness condition in A5's `_wait_rows` (§5, §14). No view
  change, no migration; A5's rule order and tab tables are byte for byte the base's.

---

## 11. The twenty-eight facts at the base — how each is handled

| # | Fact | Handling (where) |
|---|---|---|
| 1 | three apps mount the shell through `build_routers` | B6's router appended there once; a test drives each app (§8, P7) |
| 2 | production composed no `StoryV3Service` | NR-2 (A) ruled: one wiring row; the router still takes `story_v3=None` and degrades visibly |
| 3 | §10's routes are the spec's names; pages live under `/ui/v3/` | default names (§2); recorded as a pending item |
| 4 | a literal segment loses to a UUID parameter registered earlier | B6's router before the UI router; a test proves `/ui/v3/seasons/new` |
| 5 | A1's form carries one note, no targets, answers JSON | P3/P5 post to it as it is; P6's endpoint carries targets |
| 6 | B2's intake form is idempotent without a key; `TREND` refused before any write | the intake form posts there until P6; P6 always supplies a page-minted key |
| 7 | the reopen form mints a RANDOM key when keyless | B6's forms always carry a page-minted key |
| 8 | the Retry is A5's route and renders Recovery | a blocked tab carries the Retry form per `BLOCKED_FAILED` wait, a Recovery link per `BLOCKED_RECONCILE` |
| 9 | CSRF from the session dependency | every page and POST on `page_principal`; every form carries `csrf_token`; a tokenless POST is refused before any write |
| 10 | templates autoescape; inline scripts are blocked | the `safe` filter nowhere, no inline script, no `onclick` attribute; a markup test per tab |
| 11 | the header's tab link follows the primary action | tabs 1–3 link to their own page in every state; tabs 4–10 and Launch unchanged (S4) |
| 12 | A5 marks every tab's work screen unavailable | tabs 1–3 → `None`; the listed pins narrow |
| 13 | A5's progress counts units by job type | the three story denominators (§4.2); `TabProgress` gains no field |
| 14 | one primary action is structural | label and route only, tabs 1–3 (§4.4) |
| 15 | Tab 2 has no gate | no gate control of any kind; its one action is the `Next` link |
| 16 | Tab 3's data is B5's read model | rendered as it stands; no second read model |
| 17 | a round blocked on a FAILED member reads `idle` | the blocked state from A5's waits; a thin read names the job |
| 18 | status and waits have one source | `season_view` first; the body renders FOR the status (§4.5) |
| 19 | the bible critic's findings are never a document | the failed job's `detail`; no report that does not exist |
| 20 | idempotency is keyed per command | a key minted once per page render in every command form |
| 21 | a refused POST gives back what was typed | re-render with the error AND the submitted values |
| 22 | the staging route set is pinned exactly | each package moves the set and the three counts in its commit |
| 23 | A5's tests build the first composition | B6's state tests drive `serve._build_app(world)`; P7 drives all three |
| 24 | the season's own owner must be signed in | every case signs in the owner who created the season; the foreign owner is its own case |
| 25 | a test green alone can fail in its directory | nothing left behind, no scope shared between a read and a writing case; the sweep runs the whole of `tests/integration/v3` |
| 26 | order jobs by enqueue position | the tests use the supports; the denominators use the durable position (§4.2) |
| 27 | a tier note has one legal body | the select offers the other values only; B5 refuses a forged one and the tab shows it |
| 28 | "loading" is a server render, "error" an error block | followed; proved the way A5 proves them |

## 12. The lessons B6's own surfaces carry (L1–L34 carried, L35+ from B5's review and check, S1–S8, N1–N5)

The report's lessons table names each check's test. **What B5's review, fix round and check add
(L35–L41), as requirements on B6's surfaces:**

- **L35** (review `season_critic.py:534` — a verdict on a subset): a tab never derives "nothing is
  wrong" from a subset. Tab 3 shows the WHOLE season report as it stands; it re-derives nothing.
- **L36** (review `finalization.py:391` — "the first stored output" read as the one that stands):
  a tab reads the CURRENT record through the store; a job's input is read only where it is the
  authority (the LOCK authority before the bible exists — §3).
- **L37** (review `finalization.py:553` — a survivor's stale stored continuity): Tab 3's
  `version_status` is B5's field, read against the persisted binding (B5's finding 8) — never
  recomputed in a template.
- **L38** (review `bible_revision.py:248`, fix 6 — an output field dropped in silence): a form
  field is posted or refused by name; never dropped (N2).
- **L39** (review `core/jobs.py:435`, fix 7 — a COMMITTED approval passed a "this transaction"
  proof): the analogue on B6 — a form rendered from a page that is no longer current (an old
  activation, a moved revision) is refused by A1's three-way comparison, and the page shows the
  refusal and the typed text (§7 rule 5).
- **L40** (review `story_lock_view.py:738`, fix 8 — a recomputed binding; the missing-document
  blocker): `approve_blockers` is rendered verbatim, every line; B6 computes no blocker of its own.
- **L41** (the review's SHOULD-FIX `test_b5_end_to_end.py:267` — an unscripted test asserted over
  EMPTY data, so its checks never ran): a B6 "every element" test asserts the element's presence
  over NON-EMPTY data (findings that exist, proposals that exist, a blocker that exists) — a test
  that would pass on an empty set proves nothing.
- **L42** (check `bible_revision.py:279` — new code tested on one canonical shape only): the pure
  assembly is tested over several valid shapes (Thai text, a multiline note, a whitespace-only
  note, a section path with digits), never the canonical alone.
- **L43** (check `season_rules.py:748` — a wrapper escalated what it did not introduce): B6's
  wrappers add no severity and no blocker of their own: every refusal shown is the service's own
  code and message.
- **L44** (check `season_rules.py:363` — an authorization never spent): the analogue — an
  idempotency key is spent by the first POST it names: a replay shows the post-command page and
  writes nothing (N3).

## 13. Test homes (the report restates every clause with file and case)

| Package | File |
|---|---|
| P0.5 | `X/integration/v3/test_b4_carry_over.py`, `X/unit/pipeline/test_b4_carry_over_pure.py`, `X/integration/v3/test_b5_carry_over.py` |
| P1 | `X/integration/v3/test_v3_story_views.py` |
| P2 | `X/unit/review/test_v3_tab_vector.py` (additions beside A5's cases; the listed flips), `X/integration/v3/test_ui_story_shell.py` |
| P3 | `X/integration/v3/test_ui_tab1_script.py` |
| P4 | `X/integration/v3/test_ui_tab2_bible.py` |
| P5 | `X/integration/v3/test_ui_tab3_story.py` |
| P6 | `X/unit/review/test_v3_story_forms_pure.py`, `X/integration/v3/test_ui_story_forms.py` |
| P7 | `X/integration/v3/test_b6_end_to_end.py` |

**Recorded deviation (page-dependent tests of P2):** the two P2 cases that walk a tab PAGE's
selectors are parametrized over the V3 pages; in P2 they run over A5's pages (Home, the Episodes
board, Recovery, Waits) and are green there, and each of P3–P5 adds the page it creates to their
parameter lists — no commit carries a red test, and every case drives the real route.

**A5's Costs page is not on that list (a finding, A5's own gate):** `GET …/costs` answers 404
`NOT_FOUND` ("season has no setup budget account") for a season without a budget account — the
page assumes one exists. It is A5's route and A5's rule; B6 records it and walks the five
pages that render for such a season (Home, the Episodes board, Recovery, Waits, Amendments).

**Reading cases share one real scope.** A lockable 24-episode scope costs about half a minute; the
read-only cases of a file take a module-scoped scope built through the real surfaces, and a writing
case builds or takes its own — no scope is shared between a read case and a writing case.

**P7's file, as built** (`X/integration/v3/test_b6_end_to_end.py`, 29 cases):
`test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms` — one season from the intake
page to `STORY_LOCKED` on the composed staging worker (`build_handlers(world)`), nothing scripted but
the one architect answer that renumbers episode 3's beats (B5's P12 recipe); every page is read at every
step, the header agreeing with each body, one primary action to a page, the bar in basis points
(Tab 1 0 → 10 000; Tab 2 0 → 10 000; Tab 3 n of N → 10 000 → 9 583 during the Revise → 10 000).
`test_each_tab_renders_each_of_its_states_through_its_real_route[<18 rows>]` and
`test_b_t12_every_clause_is_mapped_to_a_named_test` — the clause map (`B_T12_CLAUSES`, `ROW_MARKERS`):
every home exists, each real-route case reaches a client and its module a real app, and each row's
marker is asserted in its modules. `test_each_tab_page_has_exactly_one_primary_action` — 19 pages in 19
states (the intake page; Tab 1 quota, blocked, queued, the gate, rejected, reopened, locked; Tab 2
writing, quota, blocked, done; Tab 3 the gate, the gate at an open CRITICAL, a Revise round, locked,
unreadable, no story service).
`test_each_app_serves_every_b6_route[staging|the-first-composition|production]` — §8. The two Tab 3 states of §5.1. **The V1
sweep:** `test_no_v1_route_handler_or_template_file_changed` reads the REPOSITORY (`git diff`/`ls-files`/`show` against the base): it holds
in the checkout and, on a `git archive` export, says `fatal: not a git repository` — it is not run on
exports. `test_a_v1_page_carries_no_b6_artifact` reads the three V1 pages the offline staging app
renders for a signed-in owner (`/ui/intake`, `/ui/seasons`, `/auth/login` — a V1 season's own pages need
a V1 season, which the offline world cannot create) and the nine V1 templates at source: none names a
`v3_` template or a B6 route.

**A base fact the P7 tests met:** an app registers path TEMPLATES (`/ui/v3/seasons/{season_id}/script`),
so a route is looked up by its template, never by a season's concrete path; and a `<progress>` bar is
rendered in basis points (`value="0" max="10000"`), as A5's own tests read it.

**The stale view, proved by BEHAVIOUR (P7, `X/integration/v3/test_ui_story_shell.py` +
`b6_poll_harness.js`).** P2's `test_the_served_poll_compares_the_rendered_state_and_never_reloads_by_itself`
reads the served script token by token; the mutation that makes `checkStale` return before it ever
shows the banner stayed GREEN against it (every token still present). `test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it`
therefore RUNS the served script — in Node (`/usr/bin/node`, v22; the test fails loudly where Node is
absent, it never skips) over the REAL Tab 1 page the app returned, turned into a tree of elements —
with payloads handed to a stubbed `fetch`: the same state → the banner hidden; another status →
SHOWN, naming the rendered and the current status, one link to this very page; the same state again →
hidden; the header's tabs still update and a story tab's link stays its own page; no `location`
assignment, no `reload()`, nothing submitted or clicked; every node outside the header's tabs and the
two banners identical before and after, a half-typed note included. Four mutations go red against it
(banner never shown; made to reload; never hidden again; made to clear text areas).

## 14. Shared surfaces — every file and row B6 edits

- **`S/review/v3_progress.py`:** `_TAB_STAGE_JOBS` rows "1"–"3"; the call to the story
  denominators in `_progress_by_stage`; `unavailable` for tabs 1–3; `_primary_action`'s label and
  route for tabs 1–3; `_waiting_items`'s `decide_route` for the two B gates; and — v0.1.10, a
  listed row with its reason (review finding 9) — `_wait_rows`: one readonly SQL condition that
  leaves the open provider operation of a LIVE job out of the waits (the rule order and the four
  tab tables stay byte for byte A5's; `test_no_v1_route_handler_or_template_file_changed`).
- **`S/review/v3_ui.py`:** `_POLL_JS` and its docstring only.
- **`S/review/templates/v3_base.html`:** line 26 only. **`v3_home.html`:** the "New season" link.
- **`S/api/compose.py`:** one `routers.append(build_v3_story_ui_router(...))` before the UI router.
- **`S/pipeline/production.py`** (NR-2 A, P7): the `story_v3` field, its construction, one row of
  `services`; and (v0.1.10, the fix round) `register_b2_prompts(db)` and the five
  `bind_*_replacement(db, jobs)` calls in `build_production_world`, their imports beside the
  other `story_v3` ones.
- **New:** `S/review/v3_story_views.py`, `v3_story_progress.py`, `v3_story_forms.py`,
  `v3_story_ui.py`; the templates of §6.
- **P0.5's sites:** `S/story_v3/plan_episode.py`, `episode_critic.py` (read only), `propose.py`,
  `season_rules.py`, `season_critic.py`, `season_join.py`, `bible_revision.py`.
- **Expected untouched:** `S/review/v3_api.py`, `S/review/api.py`, `S/review/render.py`,
  `S/core/`, `S/contracts/`, `S/llm/`, `S/workers/`, `S/pipeline/` beyond the NR-2 row,
  `S/story_v3/` beyond P0.5 (the fix round touches `plan_episode.py` alone, a P0.5 site), the
  prompt modules (byte-identical texts), `tests/lock_tracer.py`,
  `LOCK-ORDER.md`, every applied migration.
- **Shared test files (additions beside existing cases; never a deletion, a skip or a weakened
  assertion):** `X/unit/api/test_serve_entries.py` (`B2_HEAD_ROUTES`, the count, the docstring);
  `test_b4_end_to_end.py:164-168` and `test_b5_end_to_end.py:210-214` (the literal count);
  `X/unit/review/test_v3_tab_vector.py` — `test_matrix`'s F assertion narrows to tabs 4–10 and
  Launch; `test_every_tab_carries_the_unavailable_marker_in_phase_a` narrows the same way and takes
  the name of what it proves; the `/gates/` pin keeps tabs 4, 10 and launch and names tabs 1 and
  3's pages; the two per-stage progress cases keep their words for the V1 job types and gain the
  story rows beside them.
- **A5's suites:** `test_ui_shell.py` stays green unedited (`test_disabled_tab_links_keep_the_selected_episode`,
  `test_unavailable_tabs_show_a_reason_and_no_enabled_gate_action`). **One expected flip, a listed
  row with its reason:** `test_a5_at7.py::test_at7_7_unavailable_phases_show_their_reason` counts
  ELEVEN "ships with phase" markers and requires "phase B" in the page — fact 12 makes tabs 1–3
  (the only phase-B tabs) available, so it narrows to the eight later tabs, and a B6 case proves
  tabs 1–3 carry no marker.

## 15. Defaults pinned by this note, and what stays open

| Item | Pin |
|---|---|
| NR-1 | RULED, the default (§7) |
| NR-2 | RULED (A) (§8) — built in P7 as §8 pins it |
| The §10 route names | `/ui/v3/seasons/{id}/script`, `/bible`, `/episode-builder`; `/ui/v3/seasons/new` — **pending item** for the orchestrator |
| The denominators' mechanism | §4.2 — overrules "at or after the fence" for story units, with the reason |
| The approved proposal | §3 — the LOCK authority's hash, keyed to the effective approval |
| Tab 2's job | the latest GENERATION bible job (§3) |
| The header link and the stale view | §4.3 |
| Tab 1's primary-action element | the gate panel's heading (two or three Approve buttons sit under it; none is privileged) |
| "Revise these too" text | pre-filled, visible, editable (§7 rule 9) |
| EN translation-side | recorded (§10, B4-2); the brief's rule stands |
| P2's page-dependent cases | the deviation of §13 |

**NEEDS RULING (none stops a package):** P0.5's B5-2 (the demand list — §10; the Codex review
lists it again as BLOCKING, finding 10: a prop used in two states loses its state and holder in
the derived demand — a field on B1's `LogicalDemandV3` and a regenerated schema, a contract
change the brief stops at); **the production composition's worker** (§8 — it declares no story
handler, so the jobs its app's intake enqueues are never claimed there; review finding 1's first
half — a live story lane is phase G's). **Closed by the fix round (v0.1.10):** F-1 and the
production retry bindings.

## 16. Transactions and locks

B6 opens no transaction that is not `readonly=True`: every page is a display read (A5's
`season_view`, the P1 builders, B5's `story_lock_view`); every write is the existing service's own
audited transaction (`V3DecisionService.decide`, `submit_v3_intake`, `reopen_v3_gate`,
`retry_failed`). No tracer registry entry; `LOCK-ORDER.md` is not edited. P0.5's fixes add no
transaction and no lock: a readonly predicate, a pure comparison, one optional reader under the
caller's held transaction.

## 17. Design-note edits (every edit after v0.1 is listed here before its commit)

- v0.1 (P0): the note as written before any code.
- v0.1.1 (before P0.5's commit): §10 — B5-3's fix is one optional `accepted` reader in the
  shared `_invalid_dependents`, wired at BOTH callers (`revalidate_stored` in
  `season_critic.py` and `revalidate_forward` in `season_join.py`, the automatic round's
  stopping decision, which read a pre-existing MAJOR the same way) with a red-then-green case
  for each; §10 records the control whose driver P0.5 changed and the base fact F-1 (an
  in-flight operation reads `blocked` through A5's rule order — a ruling on the view needed).
  The brief's "controls unedited" cannot hold for that one test; its assertions do.
- v0.1.2 (before P1's commit): §3 — `StoryV3Store.read` as built (a model-invalid payload is
  pydantic's `ValidationError`, not the promised `Conflict`; B6's pages catch both); §3.1 —
  where P0.5's code landed; §13 — the P2 page-dependent cases' deviation was already pinned.
- v0.1.3 (before P2's commit): §4.3 — the header link of tabs 1–3 is the tab's own page
  WHATEVER the action's route (the first draft followed the enabled `Next` of a done Bible tab
  to Tab 3's page; the brief's fact 11 says own page in every state and the shell test caught
  it); the script keeps a `STORY_PAGES` map for it. §13 — A5's Costs page 404s without a budget
  account (a finding); the walked page list names the five pages that render.
- v0.1.7 (before P6's commit): §7 — the field grammar and its names; what the assembly refuses by
  name and what is left to the service's own message; a refused POST answers the page at the
  error's own status, read again over the current records; the tier selects offered (no
  unpromoted extras role); "Revise these too" and its default sentence; the keys per form.
  Tab 1's Revise is one note with optional proposal targets (tick-boxes). The intake's two hint
  lists are one hint per line or comma.
- v0.1.8 (before P6's commit): §7 — what a tab reads while a Revise round runs (the members
  are enqueued one at a time, so the bar reads N−1, never N−k; `re_planning` on the episode
  being re-planned) and the status of a tokenless or doubled POST (core's 403; the assembly's
  by-name refusal). No design moved after v0.1.7; the seven test-driver corrections the
  package's green run needed are in the report under deviations.
- v0.1.9 (before P7's commit): §8 — the production story service AS BUILT (`ProductionWorld.story_v3`
  built beside `v3_decision`, one row of `services`; the import at module level) and the finding the
  wiring makes reachable (the production composition binds no retry replacement for the story jobs —
  NEEDS RULING, not built); §5.1 — the production app as of P7 and the two Tab 3 states P7 proves (the
  quota wait, the unreadable record); §13 — P7's file as built, the V1 sweep's three pages and the
  git-read guard; §15 — the production retry bindings added to the open rulings. NR-2's option is
  built exactly as §8 pinned it at P0. §13 — the stale view proved by behaviour (a Node harness over
  the real page; the token test's blind spot found by a mutation that stayed green).
- v0.1.6 (before P5's commit): §5.1 — Tab 3 as built: the body states, the sections and their
  anchors, how a disabled Approve renders (B5's blockers only), what a handlerless or serviceless
  composition shows, the production app at this package; §3 — `last_gate_decision` (P3's read
  generalised to any gate).
- v0.1.5 (before P4's commit): §4.2 — a FAILED or CANCELLED bible job accepted nothing (found in
  P4 through the real handler: the bar stood at 2 of 2 on a blocked tab; one new unit case, red on
  the base). §5 — the in-flight reading of an open operation of a live job (`wait_action` answers
  `in-flight`; F-1's handling on B6's pages). §5.0b — Tab 2's body state and the job's standing.
  §3 — `BibleJobView.attempt` (the highest content attempt whose call is frozen). §15 — F-1 listed
  as a pending ruling that stops no package.
- v0.1.4 (before P3's commit): §3 — two thin reads P3 added (`wait_subjects`, an operation
  alert's job resolved through `provider_operations`; `last_concept_decision`, the decision that
  closed the LOCK gate last — "rejected" is read from it, never from the planning state). §5 —
  pinned while building: the tab `basis` is rendered in the tab's own body (A5's shell renders
  none); one `data-primary-action` element in every state (the gate heading, or a disabled `Next`
  with its reason); one idempotency key per FORM (two forms are two commands — the brief's fact 20
  says "once per page render", which one key per page would make one key for several commands);
  the retry time in UTC to the minute; a tab lists its own track's waits. §5.0a — Tab 1's body
  state and its one derivation rule. §5.2 — the intake page extends V1's `base.html` alone and
  keeps the shell's sign-out form (chrome, not the tab's action). §6 — the full anchor list and
  the `{% call %}` lesson. §13 — the P2 page list gains `script`.
- v0.1.10 (the fix round of the Codex review, 1 Dec 2026 — `chains/b6/REVIEW.md`, NO-GO, ten
  BLOCKING findings; eight fixed, two stay open): header; §5 — a call in flight is not a wait
  (finding 9: the liveness condition in A5's `_wait_rows` — the option §10 named — and the
  in-flight row out of the blocked panel); §5 — a model-invalid intake is every story tab's error
  block (finding 8); §7 — rules 10–12 ("Revise these too" refused for a valid episode, finding
  6; a LOCK form's proposals are its activation's round, finding 5; a refused POST whose gate is
  gone keeps the draft, finding 4); §8 — a SEASON_CONCEPT decision works without the story
  service (finding 7), B2's prompts and the five replacement bindings in the production
  composition (findings 1 and 2), and the worker's missing story handlers recorded as the open
  half of finding 1; §10 — F-1 resolved; §14 — the `_wait_rows` row and the `production.py`
  additions; §15 — the open items. Also of the round, in P0.5's site: a job that reached its
  second architect call before the translation-only repair drives that call instead of starting
  a translation that the in-flight call refuses (finding 3; `_later_architect_frozen`,
  `S/story_v3/plan_episode.py`). Tests: one per finding, each red on a pristine export of
  `79e43c3` (`wip/b6-fix1-red`, `470dce8`) — the report's "Fix round" section lists them.
— end of note —

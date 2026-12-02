# B6 build (GLM): tabs 1–3 — Script Maker, Bible, Episodes — built into the phase A shell (A5)

> **Opus rulings, 29 Nov 2026 ~08:20Z (operator full autonomy) — NR-1 and NR-2 are RULED; build these, do not stop on them.**
> - **NR-1 (Tab 3 Revise forms): the default.** Three thin form endpoints in a new B6 module over the existing B5/B2
>   services (A5's amendment pattern): per-episode notes, bible-section/seam Revise and the `TIER` Revise with
>   "Revise these too". They call existing service methods only: no new backend transaction, no migration. Each has
>   CSRF and owner scope, takes the note's target from the server's binding units, is idempotent on double submit,
>   and is refused server-side wherever the template disables it.
> - **NR-2 (production composes no `StoryV3Service`): option (A).** One composition row in `pipeline/production.py`
>   wires `StoryV3Service` (composition only, no new transaction), so the production app serves the Tab 3 read model
>   and the intake and reopen routes. Add a test that the production app (not only staging) serves every B6 page and
>   form route, and that pages still degrade visibly when a read model is unavailable.


Orchestrator: Opus (task of 25 Nov 2026; this brief drafted 29 Nov 2026).
- **Drafted before B5's review existed.** At brief time B5's chain (`dramabox-b5`) was stopped at its verify on one
  order-dependent red (DECISIONS, 29 Nov 04:15Z) and `chains/b5/` held no `REVIEW.md`. This brief therefore carries
  B5's **build-time** hand-off — `b5-build-REPORT.md`'s "Hand-off seam points for B6 and C" — and not its review's
  lessons. B5's review → fix → check land before your base: **Step 0 reads them and mirrors them (L35 onward)**.
- **Base:** the **shipped `feat/b5-lock` head** (B5), in a fresh worktree the launcher created for you:
  `/root/AIVORA/drama-box/.scratch/b6-tabs`, branch `feat/b6-tabs`. **HEAD is the head the launcher recorded; read it
  with `git rev-parse HEAD`** and put that SHA on the report's first content line. (At brief time the newest code was
  `644c96f`, B5's build head; every anchor below was checked there by a scripted line check — 286 lines and 17
  symbols, zero drift. Your head differs: B5's verify-regression fix and its review, fix round and check land first.
  **Record it, do not "fix" it.**) The migration tail there ends at B5's `0084_v3_lock_approval_provenance.sql` —
  **B6 owns no migration** (below).
- **The design note does not exist yet; P0 writes it.** §11 gives B6 its note **"with the diff"**: package P0 writes
  `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B6-design-note.md` (main checkout, absolute path — like
  the report; **not committed**) **before any code**. It pins, at minimum: each tab's states from §10, each mapped to
  the route and the template that render it; the one primary action per tab; which B2–B5 route or read model each
  element calls; CSRF and owner scope on every mutating form; how a disabled Approve (an open CRITICAL) renders; the
  progress denominator of each tab (§10's table); the header's link rule for tabs 1–3; the form-field → note → target
  mapping of every form; the behaviour in each of the three apps; every template, route and test home; the P0.5 fix
  sites; the handling of each fact below. **No separate critique step** — the one Codex review covers note and code
  (A5's precedent). The note is the build's authority: keep it current (update it before every commit) and list
  **each such edit** in the report under "Design-note edits". You may fix anchor drift in it (and must list each);
  **a design change is `NEEDS RULING`**. Stop the package that needs it, write its red test and the finding in the
  report, and continue with the packages that do not depend on it. Never weaken an acceptance test, never reopen
  A1's, A2's, A3's, A5's, B1's, B2's, B3's, B4's or B5's notes or builds.
- **Two rulings are open at brief time — NR-1 and NR-2** ("Open rulings"). Read their status at Step 0: if
  `DECISIONS.md` or the note records a ruling, build the ruled option; if an item is still open, build **the default
  this brief names** and say so in the report.
- **Risk:** B6 edits a shell that three apps serve. Surfaces that must not move: (a) **the decision transaction** —
  B6 never edits `S/core/v3_gates.py` or `S/core/v3_approvals.py`; its forms assemble the typed `V3DecisionCommand`
  and call the existing `decide` (A5's amendment-confirm precedent, `S/review/v3_ui.py:684-736`); (b) **A1's and
  B2's routes** — `S/review/v3_api.py` is not edited (B5's hand-off: a form endpoint that carries targets is "B6's
  route or a ruling — never a change to A1's"); (c) **B5's read model and story code** — `S/story_v3/` is not edited
  beyond P0.5's sites; B6 consumes `StoryLockView` as shipped (a missing field is a finding, never an edit);
  (d) **the contract package** — nothing in `S/contracts/` changes: `make contracts-check` stays 146 schemas / 118
  valid / 190 invalid, and B6's view models are pydantic models outside it (B5's P12 precedent); (e) **A5's status
  rule order** (`S/review/v3_progress.py:641-661`) and its episode tabs — B6 edits only the listed rows;
  (f) **V1's UI** — no V1 route, handler or template file is edited; (g) **the registered prompt texts** —
  byte-identical.
- **Scope: B6 only.** B7 is the extension flow; C owns tab 4's screen. See "Not in B6".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Record the status of NR-1 and NR-2** in the report: ruled (which option, citing the line) or open (the default
   you build).
3. **Re-verify every anchor in this brief at YOUR base** (OB-9). The anchor table below was verified by a
   scripted line check at `644c96f` (brief-time facts — re-verify, don't trust): sweep each symbol (grep, then Read
   the lines — never bulk-read), and record every drift line in the report's "Anchor drift" section. **Known drift to
   expect at your base** (B5 lands these after `644c96f`):

   | Anchors as written (at `644c96f`) | B5 moves them because | What to do |
   |---|---|---|
   | `S/story_v3/story_lock_view.py` (`StoryLockView :238`, `build_story_lock_view :687`), `story_lock.py` (`TIER_VALUES :99`, `parse_revise :176`), `commands.py` (`story_lock_view :241`) | B5's review → fix → check may edit its own read model and handler | re-read; Tab 3 renders the fields as they stand at your base, never the list in this brief |
   | `S/review/v3_api.py` (`:311` the read route, `:142` A1's form, `:320` the reopen form), `S/api/compose.py` (`build_routers :255`, the UI router `:298-309`), `S/pipeline/production.py` (`:383-398`) | a B5 fix may touch its route, a composition or the production wiring | re-read |
   | `S/story_v3/plan_episode.py:409`, `episode_critic.py:367`, `propose.py:178` (P0.5) | B5's verify-regression fix or its fix round may touch B4's files | re-read before P0.5; root-cause at your base |
   | `X/unit/api/test_serve_entries.py` (`B2_HEAD_ROUTES :310`, the count `:396`), `test_b4_end_to_end.py:164-168`, `test_b5_end_to_end.py:210-214` | any B5 fix that adds a route | re-read the count; your rows flip it once more |

   **A5's UI modules are expected unchanged**: `S/review/v3_ui.py` (last touched `5dfd082`, 21 Nov — the v3-cards
   fix that added the Retry), `S/review/v3_progress.py` (`825ba4d`, 21 Nov), `v3_base.html` and `v3_home.html`
   (`28facdf`, 20 Nov), `v3_episodes.html` (`c31ab45`, 19 Nov). Prove it — `git log --oneline 73cd50e..HEAD --
   microdrama/src/microdrama/review/v3_ui.py microdrama/src/microdrama/review/v3_progress.py
   microdrama/src/microdrama/review/templates/` prints nothing (at `644c96f` the only commit under `review/` since
   B4's shipped head `73cd50e` is B5's P12, in `v3_api.py`) — and say so in the report.

   Read `b5-build-REPORT.md`'s "Hand-off seam points for B6 and C", "Anchor drift" and "Findings" (#6, #7, #14, #15)
   beside your own sweep.
4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E 'migrations/[0-9]' | sort |
   tail -4` must end `0081..0084`. **B6 adds nothing there.**
5. **Read B5's review files** — `chains/b5/REVIEW.md`, plus `FIX1_FINAL.md` and `CHECK.md` if they exist — and mirror
   their findings as lessons (L35 onward; "Lessons"). If `chains/b5/CHECK.md` exists and its first line is
   `VERDICT: NO-GO`, every `[BLOCKING]` finding it lists is **P0.5's** ("P0.5 — carry-over").
6. **Write the design note (P0)** — no code before it exists.
7. Write `b6-build-REPORT.md` (see "Report") with a "Resume here" section before your first commit; update it before
   every commit.
8. **Read "Facts at the base that shape B6" below** — twenty-eight traps, each with its required handling.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B6 row** ("Tabs 1–3 · B-T12 · With the diff"); **§10 in full** (the
   tab table — route, scope, progress denominator, primary action — the state list, and tab 3's controls); **§12
   B-T12**; §0 ("Mode A visibly disabled with a reason"); §3.1–§3.3 (the intake, the proposal job, the LOCK decisions —
   what tab 1 shows and posts); §4.1–§4.3 (the bible, tiers, the demand list — tab 2, and tab 3's demand counts);
   §5.1–§5.3 (episodes, the season critic and its blast radius, the STORY LOCK decisions and **"The STORY LOCK screen
   (R-3.5)"**); §5.5 item 3 ("Revise these too"); §6.2's closing paragraph ("A CRITICAL finding blocks STORY LOCK
   Approve. MAJOR and MINOR findings are shown"); §7.4 (waits); §9 (the two command rows — **B6 adds no command**);
   §15 rows 1–3; §20 ("Deferred after the pilot"); and the finding-map lines that cite §10 or B-T12: **C-M2** (the
   blast radius), **C-M3** (the tier controls), **C-M5** (per-pack status), **C-N20** (tab 2's `Next`), **OB-13**.
2. **`SPEC-v3.md` v0.4.6**: §3.1 (owner-only session login, CSRF, secure cookies); **§3.2** (the header's status
   icons; **N18** — "at most one primary action per tab … `Next` only navigates past a completed automatic stage and
   never approves … A disabled button shows its reason"; live updates by polling `progress.json` every 5 s in vanilla
   JS); §4.1–§4.3.
3. **`phase-A-spec.md` v0.3**: §11's **A5 row** and **A-T7** ("A-T7 with real routes and templates") — the gate B6's
   own tests are held to.
4. **`A5-design-note.md` v1.0** — the shell B6 builds into, in full: §1 (the `TabVector` contract), §2 (the status
   rule order), §4 (the read model), §6 (routes), §7 (templates), §8 (the poll), §9 (screen states — A5's reading of
   *loading* and *error*), §11 (every handler is a readonly display read or a thin wrapper over an existing service;
   no route opens a non-readonly transaction). Then `a5-build-REPORT.md` and **`chains/a5/REVIEW.md` +
   `FIX1_FINAL.md` + `CHECK.md`** — ten BLOCKING findings on this very shell, each a trap B6's edits can reopen
   (lessons S1–S8).
5. **B5 as built — what tab 3 renders**: `b5-build-brief.md` **"What B6 needs from B5"** (the routes and the read
   model's fields) and its facts 11–12; `B5-design-note.md` §3 (the STORY LOCK handler: Approve's blockers, Revise's
   notes, Reject), §6 (tier revalidation), §7 (`reopen_v3_gate`), **§8–§8.1** (the read model's pins `[b5-44]`–
   `[b5-52]`); `b5-build-REPORT.md`: P12, "Hand-off seam points for B6 and C", "Pending-ruling items" 4, 6, 19 and
   26, "Findings" 6, 7, 14 and 15, and the lessons table L1–L34.
6. **B2, B3 and B4 as built — what tabs 1 and 2 show**: `B2-design-note.md` §2 and §8 (the intake, the LOCK
   handler); `B3-design-note.md` §2 (the bible's render rule) and §7 (tiers); `B4-design-note.md` (the repair loop —
   P0.5's two sites); the record models in `S/contracts/v3_story.py`.
7. **B4's review files**: `chains/b4/CHECK.md` (three BLOCKING findings still open — cards #566–#568, **P0.5**),
   `REVIEW.md` and `FIX1_FINAL.md` (the nine, and how six were fixed); `b4-build-brief.md` "P0.5 — B2 carry-over"
   items 2–4 (the rules P0.5's three sites implement).
8. **`DECISIONS.md`**: "Phase B: Opus review rulings" (**OB-12**, **OB-13**, **OB-14**); the 24 Nov entries —
   **16:20Z** (the autonomy rule: ship and card unless a data-loss path), **17:58Z** (ruling F5: no note is dropped
   silently), 20:55Z; the 25 Nov entries — **11:00Z** (a drafter's defaults stand unless its P0 note overrules them
   with a reason), **17:10Z** (**B6 adds no backend transaction or migration**); the 28 Nov entries — **03:55Z**
   (B4's three open findings become B6's P0.5), 12:15Z; the 29 Nov entries — 02:30Z, 04:15Z.
9. **The code surface at YOUR base** (anchors verified at `644c96f`; re-verify per Step 0):

   | Surface | Anchors |
   |---|---|
   | The shell's routes (A5's) | `S/review/v3_ui.py`: `_POLL_JS :40` (its CSP docstring `:36-39`; `applyTab :80-105` — the link rule `:97-104`), `_SECURITY_HEADERS :209`, `build_v3_ui_router :217` (the optional-service docstring `:227-233`), `_csrf :238`, `_page :243-265`, `progress.js :269`, `progress.json :277`, Home `:291`, the Episodes board `:304`, `_scope_check :316-323`, recovery `:403` (a refused POST re-renders `:450-453`), **the Retry `:506-545`** (`retry_failed :534`, the "already has its retry" notice `:539-544`), the amendment impact `:640` (`new_idempotency_key :662`), **the amendment confirm `:684-736`** (`V3AmendmentConfirmCommand.model_validate :710`, `confirm :721`, the refusal `:722-730`) |
   | The shell's read model (A5's) | `S/review/v3_progress.py`: `_TAB_DONE_AT :97`, `_TAB_LABELS :109`, `_TAB_GATE :122`, `_TAB_PHASE :131`, **`_TAB_STAGE_JOBS :171-193`**, `_BLOCKING_KINDS :195`, `_WAITING_KINDS :196`, `_home_route :200`, `season_view :216-246` (`require_season_access :226`, `require_workflow :227`), `_tab_progress :447-466`, **`_progress_by_stage :523-577`** (the unit query `:553`, `progress_bp :574`), `_waiting_items :599-617` (`decide_route :611`), `_tab_vector :619-681` (**the rule order `:641-661`**, `unavailable :663-666`), **`_primary_action :693-745`** (the Decide route `:707-716`, Next `:724-732`, the disabled branch `:733-745`) |
   | The shell's templates | `S/review/templates/`: `v3_base.html` (the tab link rule `:26`, `<progress>` `:38`, `{% block v3_content %}` `:45`, the poll script `:88`), `v3_home.html` (`:14`), `v3_episodes.html` (`:29`); `S/review/render.py`: `_ENV :42` (autoescape `:44`), `render :51`; `S/review/forms.py`: `new_idempotency_key :44` |
   | A1's, B2's and B5's routes — **never edited** | `S/review/v3_api.py`: `_DECISION_FORM :33`, `_INTAKE_FORM :68-90` (Mode A disabled `:78-80`), `build_v3_router :97`, **the JSON decision `:111`**, the decision form page `:122`, **A1's decision form `:142-207`** (`target_kind`/`target_id :161-162`, ONE note `:182-183`, `model_validate :198`), `build_v3_story_router :212`, the JSON intake `:230`, B2's intake page `:246`, **B2's intake form `:256-291`** (the content-derived key `:266-283`), the JSON reopen `:293`, **the read route `:311-318`**, **the reopen form `:320-339`** (the random key `:330-331`) |
   | Session, CSRF, idempotency | `S/core/http.py`: `CSRF_HEADER :25`, `_form_csrf :41-47`, `human_session_dependency :50-61` (the check `:56-60`); `S/review/api.py`: `CSRF_COOKIE :71`, `_page_principal :129`, `_refuse_non_human_route :201`; `S/core/idempotency.py`: `CommandResult :35`, `execute :45`; `S/core/v3_gates.py`: `V3DecisionService :352`, `decide :370-383` |
   | The command and target models (read only) | `S/contracts/v3.py`: `RevisionTargetKind :31-44`, `RevisionNoteTarget :47`, `SeasonRevisionNote :52-55`, **`V3DecisionCommand :58-124`** (the LOCK Approve's target `:95-100`; a target elsewhere refused `:101-105`; REVISE ⇔ notes `:118`) |
   | The story records (B1's — read only) | `S/contracts/v3_story.py`: `v3_story_record_id :61`, `ConceptIntakeV3 :222`, `ProposalCastBrief :239`, `SeasonProposalV3 :247-272`, `ProposalRoundV3 :275-297`, `BIBLE_SECTION_PATHS :355`, `BIBLE_FREE_TEXT_SECTIONS :376`, `BibleSection :393`, `ExtrasRole :410`, `CharacterProfileFields :434`, `CharacterProfile :462`, `TbdEntry :495`, `SeasonBibleV3 :502-527`, `CriticFindingV3 :722`, `CriticReportV3 :729-746` (its scope is `episode` or `season` only); `S/story_v3/store.py`: `StoryV3Store :32` (`__init__(db)` `:35`, **`read :54`** — the current or an exact version, re-validated and hash-re-verified; a bad row is a `Conflict`, never silently absent content) |
   | B2's story service and LOCK handler — **called, never edited** | `S/story_v3/commands.py`: `ModeUnavailable :46`, `StoryV3Service :68`, **`submit_v3_intake :97-142`** (TREND refused before any write `:121-127`; the result body `:172`), **`reopen_v3_gate :208-237`**, `story_lock_view :241-262`; `S/story_v3/lock_gate.py`: `SeasonConceptLockHandler :45` (`binding :59-88` — the round's proposals are its binding units; `_approve :126`, the target check `:137-145`; `_revise :224`, the note cap `:240`), `B2DecisionService :312-341` (duplicate note keys refused), `build_b2_decision_service :344-363` |
   | B5's read model and handler — **consumed, never edited** | `S/story_v3/story_lock_view.py`: `TierUnit :88-96`, `EpisodeView :145-162` (`version_status :162`), `RoundView :223-231`, `StoryLockView :238`, `_partial_view :616`, `build_story_lock_view :687`; `S/story_v3/story_lock.py`: `TIER_VALUES :99`, **`parse_revise :176-200`** (an untargeted note, a malformed tier note and two tier notes asking different tiers are each refused whole); `X/integration/v3/test_v3_story_lock_view.py`: `_GOLDEN :81` |
   | Composition — **three apps, one function** | `S/api/compose.py`: the `Services` fields `:72`, `:77`, `build_services :80` (the registry `:149`, `register_story_lock_handler :153`, `StoryV3Service :167`, `v3_decision :191`), **`build_routers :255-310`** (the decision router `:277-283`, the story router `:291-297`, **the UI router `:298-309`**), `build_components :313-331`; `S/api/serve.py`: `_build_app :60-86` (`story_v3 :83`, `build_components :86`); `S/pipeline/production.py`: the `services` property `:378-398` (**no `story_v3`**), `production_components :662-688` |
   | B4's sites (P0.5 only) | `S/story_v3/plan_episode.py`: the repair loop `:347-478` (the translation-only branch `:383-390`; **the critic dispatch `:408-418`**; `architect = None` `:472`), `_critic_call_frozen :234-245`; `S/story_v3/episode_critic.py`: rule 4, `_line_findings :357-372`; `S/story_v3/propose.py`: **`:178`** (the Roman numeral), `_not_materially_distinct :255` |
   | Tests and supports | `X/unit/api/test_serve_entries.py`: `B2_HEAD_ROUTES :310-368`, the route-set test `:372-396`; `X/unit/review/test_v3_tab_vector.py`: `MATRIX :399`, `test_matrix :746` (the F assertion `:754-755`), `:842`, the open gate's `/gates/` route `:852-855`, `:922`, tab 1's `1/1` `:936-937`, `:970`; `X/integration/v3/test_ui_shell.py`: `_client :208-214` (`build_services`), `_sign_in :217-230`, `test_disabled_tab_links_keep_the_selected_episode :376`, `test_unavailable_tabs_show_a_reason_and_no_enabled_gate_action :395-401`; A5's other suites `test_ui_progress_endpoint.py`, `test_ui_recovery.py`, `test_ui_costs.py`, `test_ui_amendments.py`, `test_a5_at7.py`; the supports `b3_support.py` (`jobs_in_enqueue_order :212`, `planning_waits :238`, `submit_intake :315`, `run_cycles :329`, `lock_approve_command :340`, `approve_lock :380`, `staging_app :396`, `lock_scope :421`, `bible_step :467`, `bible_world :483`), `b4_support.py` (`PlannedScope :148`, `to_plan_one :188`), `b5_support.py` (`ready :306`, `lockable_scope :1037`, `require_decidable :1112`, `open_activation :1141`, `decision :1154`, `note :1317`, `episode_unit :1327`, `tier_unit :1334`, `section_unit :1342`, `seam_unit :1349`, `tier_note :1356`, `revise :1362`); `X/integration/v3/test_b5_end_to_end.py`: `_route_set :135`, **`_owners_client :294-313`**, `_decided :316-327`, `_production_app_on :848`, the route pins `:210-214`; `test_b4_end_to_end.py:164-168` |

If anything is impossible against the code, stop at a red test and explain it in the report. Do not redesign phase B.

## Facts at the base that shape B6 (verified at `644c96f` unless named; re-verify — each has a required handling)

1. **Three apps mount the shell through one function.** `build_routers` (`S/api/compose.py:255-310`) is called by every
   `build_services` composition (A5's own tests: `test_ui_shell.py:208-214`), by the staging app (`S/api/serve.py:86`)
   and by the production app (`S/pipeline/production.py:686`). **A router mounted anywhere else is missing from an
   app** — B2's L1: the staging app once dropped composed services. **Handling:** B6's router is appended in
   `build_routers`, once; the route-set pins flip with the change that flips them (fact 22); a test drives each of the
   three apps (P7).
2. **The production composition composes no `StoryV3Service`** (`production.py:383-398` sets no `story_v3`): it serves
   the decision routes and neither the intake, the reopen nor the `story-lock` read route (B5's fact 11 and finding
   14 — B2's gap, "record it, do not fix it"). **Handling — NR-2's default:** B6's router takes `story_v3=None`; a
   page or form that needs the service it lacks answers a visible NOT_AVAILABLE notice — never a 500, never half a
   page (A5's optional-service precedent, `v3_ui.py:227-233`). B6 composes no service into production; record it under
   findings.
3. **§10's routes are the spec's names; the shell serves every page under `/ui/v3/`.**
   `/ui/v3/seasons/{season_id}/episodes` is **A5's Episodes board** (`v3_ui.py:304-312`; its empty state,
   `v3_episodes.html:29`: "No episodes yet — STORY LOCK creates them.") — the board that selects the episode for tabs
   5–9, not tab 3's work screen.
   **Handling — default routes:** Tab 1 `GET /ui/v3/seasons/{season_id}/script`; Tab 2
   `GET /ui/v3/seasons/{season_id}/bible`; Tab 3 `GET /ui/v3/seasons/{season_id}/episode-builder` (A5's own label
   for tab 3, `_TAB_LABELS :109`); before a season exists, `GET /ui/v3/seasons/new`. The board keeps its route and
   its tests.
   The P0 note may re-pin a name with a reason; the report records the §10 naming as a finding.
4. **A literal segment loses to a UUID path parameter registered earlier.** Home (`GET /ui/v3/seasons/{season_id}`,
   `v3_ui.py:291`) matches `/ui/v3/seasons/new` unless B6's route is registered first: Starlette matches in order
   and FastAPI validates the UUID afterwards (probed on this venv, FastAPI 0.150.0: Home mounted first answers
   `422 uuid_parsing`). **Handling:** `build_routers` appends B6's router **before** the UI router
   (`compose.py:298-309`),
   and a test proves `GET /ui/v3/seasons/new` is the intake page.
5. **A1's decision form carries one note, no note targets, and answers JSON.**
   `POST /ui/v3/seasons/{season_id}/gates/{gate}/decision` (`v3_api.py:142-207`) carries the command-level `target`
   (`v3_api.py:161-162` — a LOCK Approve's proposal) and ONE note (`v3_api.py:182-183`). It cannot express a STORY
   LOCK Revise: `parse_revise` refuses an untargeted
   note whole (`story_lock.py:183-200`). **Handling:** NR-1. Until the endpoints land (P6), tabs 1 and 3 post Approve,
   Reject and tab 1's single-note Revise to this route as it is.
6. **B2's intake form answers JSON and is idempotent without a key**: a keyless POST derives its key from the owner
   and the content (`v3_api.py:266-283`); `mode=TREND` is refused before any write (`commands.py:121-127`).
   **Handling:** the intake form posts to it until P6; P6's endpoint always supplies a page-minted key (fact 20).
7. **The reopen form derives a RANDOM key when keyless** (`v3_api.py:330-331`), so a double submit sends two keys; the
   command's own guard ("no activation already open") refuses the second. **Handling:** B6's forms always carry a
   page-minted key.
8. **The Retry is A5's route and it renders the Recovery page.** `POST /ui/v3/seasons/{season_id}/recovery/retry`
   (`v3_ui.py:506-545`) takes `job_id`; a second click finds the existing replacement (`:539-544`). **Handling:** a
   tab's blocked state carries the Retry form for each `BLOCKED_FAILED` wait and a link to Recovery for
   `BLOCKED_RECONCILE`. B6 adds no retry route and dispatches no work itself (S7).
9. **CSRF is checked by the session dependency, from a header or a form field.** `human_session_dependency`
   (`S/core/http.py:50-61`) reads `X-CSRF-Token` (`:25`) or the `csrf_token` form field (`:41-47`) on every unsafe
   method; a page gets the token through `_csrf` (`v3_ui.py:238-241` — the `md_csrf` cookie, `review/api.py:71`).
   **Handling:** every B6 page and POST depends on the same `page_principal`, and every B6 form carries
   `<input type="hidden" name="csrf_token">`; a test posts each form without the token and gets the refusal before
   any write.
10. **Templates autoescape; inline scripts are blocked.** `render` loads with `autoescape=select_autoescape(["html"])`
    (`render.py:42-48`); the CSP lets scripts come from `self` only, which is why A5 serves its poll as an asset
    (`v3_ui.py:36-40`, `:269-275`, `v3_base.html:88`). **Handling:** no `|safe`, no inline `<script>`, no `onclick` in
    a B6 template; a test puts `<script>` in a title, a note and a finding's evidence and finds it escaped.
11. **The header's tab link follows the primary action.** `v3_base.html:26` and `_POLL_JS.applyTab`
    (`v3_ui.py:80-105`) link an enabled action to its route and a disabled one to Home `?tab=N` (plus the selected
    episode). **Handling — default:** for tabs 1–3 the link is the tab's own page in every state; tabs 4–10 and Launch
    keep A5's rule unchanged — `test_disabled_tab_links_keep_the_selected_episode` (`test_ui_shell.py:376`) stays
    green unedited (S4).
12. **A5 marks every tab's work screen unavailable**: `unavailable_reason` (`v3_progress.py:663-666`), asserted on
    every matrix row (`test_v3_tab_vector.py:754-755`) and again at `:842`. **Handling:** tabs 1–3's marker becomes
    `None`; tabs 4–10 and Launch keep theirs; the pins narrow, never weaken (listed rows).
13. **A5's progress counts logical work units by job type.** `_progress_by_stage` (`v3_progress.py:523-577`):
    `required` is the number of distinct `logical_work_id`s of the tab's `_TAB_STAGE_JOBS` types on the planning
    track at or after the fence; `accepted` counts a unit with any SUCCEEDED job; `progress_bp` is `None` when
    nothing is required. `TabProgress(required, accepted, progress_bp, basis)` is a registered contract — **B6 adds
    no field**. Three consequences: (a) no `story_v3.*` type is named, so tabs 1–3 are indeterminate for a V3 season
    (B5's fact 12 — B6's row); (b) `bool_or(SUCCEEDED)` reads a RE-RUN unit as accepted the moment a later round is
    queued — after a LOCK Revise, tab 1 would read 100% while round k+1 runs; (c) the bible stage is ONE job with TWO
    calls, and tab 3's units only come into existence as episodes are enqueued (planning is strictly in order), so
    neither `2` nor `N` can be read off the job rows as they are. **Handling — default denominators (the P0 note pins
    the mechanism and may overrule these with a reason):** Tab 1 `required = 1`, accepted only when the unit's LATEST
    attempt at or after the fence SUCCEEDED; Tab 2 `required = 2`, accepted = the generation call and the critic call
    settled in the bible job's current attempt; Tab 3 `required = N` (the LOCK authority's episode count), accepted =
    the packs whose latest plan attempt at or after the fence SUCCEEDED — and while the season critic and the
    promotions run, the bar stays at N/N with the "then season-critic checks" phase named in `basis`. Every tab's
    `basis` states its denominator in the operator's words. V1 job types behave exactly as A5's tests pin.
14. **"At most one primary action" is structural**: every `TabVector` carries exactly one `TabPrimaryAction`
    (`_primary_action`, `v3_progress.py:693-745`). **Handling:** B6 changes only tabs 1–3's `label` and `route`.
    Tabs 1 and 3 — `Decide …` to their own page while the gate is open, otherwise A5's disabled `Next` pointing at
    their own page. Tab 2 — `Next` enabled to Tab 3's page once the stage is done, otherwise A5's disabled `Next`
    pointing at Tab 2's page. A5 pins the open gate's route as `/gates/…` for tab 3 (`test_v3_tab_vector.py:852-855`)
    — a listed row.
15. **Tab 2 has no gate** (`_TAB_GATE :122` names tabs 1, 3, 4, 9, 10 and launch), so A5 never marks it
    waiting-for-you. **Handling:** Tab 2 renders no gate control of any kind and its one action is the `Next` link
    (C-N20); a test finds no `<form>` and no `/decision` in its HTML.
16. **Tab 3's data is B5's read model, reached through one service method**:
    `StoryV3Service.story_lock_view(principal, season_id)` (`commands.py:241-262` — the owner probe, a readonly
    transaction, `build_story_lock_view :687`). `decision` is NOT a command: B6 copies its concurrency fields and
    adds the season, the action, a fresh
    key and the notes or the reason. `_GOLDEN` (`test_v3_story_lock_view.py:81`) is the shape B6 builds against (B5's
    pending item 6). **Handling:** Tab 3 renders the fields as they stand at your base; B6 writes no second read
    model for STORY LOCK.
17. **A round blocked on a FAILED or CANCELLED member reads `idle` on the read model** (B5's pending item 26).
    **Handling:** a tab's blocked state comes from A5's waits (fact 18), never from `round.state`; a thin plain read
    names the blocked job's type and episode.
18. **Status and waits have one source — A5's `V3SeasonProgress`.** The rule order (`v3_progress.py:641-661`):
    blocked → waiting for you → waiting for quota → running → locked → done → not started. `view.waits` carries each
    wait's kind, `effective_at` (the `retry_at`), `job_id` and `cause`. **Handling:** every tab page calls
    `projection.season_view(principal, season_id)` first — it runs `require_human_owner`, the owner probe and the
    `v3` workflow check (`v3_progress.py:216-246`) — and renders its body FOR that status. B6 writes no second status rule; a tab
    body never contradicts its header.
19. **The bible critic's findings are never a document.** They "ride the repair prompt as the attempt's findings
    (never persisted)" (`bible.py:147`), and `CriticReportV3.scope` is `episode` or `season` only
    (`v3_story.py:729-746`). A failed bible job names the LAST attempt's findings in its failure detail
    (`bible.py:691`). **Handling:** Tab 2's blocked state reads the failed job's detail; Tab 2 renders no critic
    report that does not exist.
20. **Idempotency is keyed per command.** `IdempotencyService.execute` (`S/core/idempotency.py:45`) returns the stored
    response for the same key and raises `IdempotencyConflict` for a reused key with other parameters. **Handling:**
    every B6 form that mints a command carries a hidden `idempotency_key` minted ONCE per page render
    (`review/forms.py:44`, as A5's amendment impact does, `v3_ui.py:662`), so a double-click or a refresh replays.
21. **A refused POST must give the operator back what they typed.** A5's POST handlers re-render their page with
    `error={"code", "message"}` (`v3_ui.py:450-453`, `:722-730`) — and drop the form. **Handling:** B6's wrappers
    re-render with the error AND the submitted values (escaped), naming what was refused (the note keys, the
    blockers, both budget numbers).
22. **The staging app's route set is pinned exactly.** `B2_HEAD_ROUTES` — 54 routes, 23 carrying `/v3`
    (`test_serve_entries.py:310`, `:395-396`); B4's and B5's end-to-end files import the constant and pin the count
    literally (`test_b4_end_to_end.py:164-168`, `test_b5_end_to_end.py:210-214`). **Handling:** each package that adds
    a route updates the set and the count in the same commit — P3, P4, P5 (one page each) and P6 (three POSTs): the
    final set is **61 routes, 30 carrying `/v3`**.
23. **A5's own tests build the first composition, not the staging app**: `test_ui_shell.py:208-214` goes through
    `build_services`. **Handling:** B6's tests drive the staging app (`serve._build_app(world)`) for every state that
    needs B2–B5's records and jobs, and `build_services` where A5's seeded seasons suffice; P7 drives all three.
24. **The season's own owner must be the signed-in principal** (B5's L28; `b3_support.staging_app :396`,
    `test_b5_end_to_end._owners_client :294-313`): a second owner's `404` proves nothing. **Handling:** every B6 case
    that reads a season signs in the owner who created it; the foreign-owner negative is its own case.
25. **A test that passes alone can fail in its directory.** B5's chain verify failed twice on two cases of
    `test_scheduler_recovery.py` that pass solo (29 Nov 03:53Z and 07:21Z): something B5 added changes what the
    scheduler fires when the whole of `tests/integration/v3` runs. **Handling:** B6's tests leave nothing behind — no
    module-level registration, no schedule, no cached row, and no scope shared between a read case and a writing case
    (B5's finding 19) — and the end-of-build sweep runs `tests/integration/v3` as the chain does: the whole directory
    in file order, not B6's files alone.
26. **Order jobs by enqueue position, never by `created_at`** (`b3_support.jobs_in_enqueue_order :212`; B5's fact
    20): the fake clock gives several jobs one instant. **Handling:** B6's tests that count or order jobs use the
    support helpers.
27. **A tier note has one legal body, and B5 refuses three requests by name.** A `TIER` note's `body` is the bare
    tier value (`story_lock.py:99`, `:176-200`); `apply_tier_update` refuses the tier the key already has and an
    unpromoted extras role (B5's pending items 4 and 19; `test_v3_tier_revalidation.py:377`). **Handling:** the tier
    control offers `requested_tier_values` without the current one; a forged POST is refused by B5's code and the tab
    shows the refusal.
28. **A5 reads "loading" as a server render and "error" as an error block** (A5 note §9: "loading: server render (no
    skeleton); error: `error` block re-render (4xx/5xx)"). **Handling:** B6 follows both readings and proves them the
    way A5 does: the poll, its endpoint and its failure banner are on every tab page, and a refused read or POST
    renders the tab's error block with the header intact.

## What B6 is (and is not)

**B6 is the UI of steps 1–3, and nothing behind them.** Three pages in A5's shell, the rows they need in A5's tab
table, and thin wrappers over services that already exist. B6 adds **no backend transaction, no command, no migration
and no LLM step**. If a §10 state seems to need a route that B2–B5 do not provide, that is **`NEEDS RULING`** (NR-1
names the one found while drafting): stop that state's package with its red test written, record the finding, and
continue with what does not depend on it.

### The tabs, state by state (phase-B §10; master §3.2)

Every page extends `v3_base.html` — the header, the poll and the stage notes are A5's — and fills `v3_content`
(`v3_base.html:45`). Status, waits and `n%` come from A5's vector (fact 18); the body is what that status means for
the tab's own records.

| §10 state | Tab 1 — Script Maker (`/script`) | Tab 2 — Bible (`/bible`) | Tab 3 — Episodes (`/episode-builder`) |
|---|---|---|---|
| empty | No season yet: the intake page `/ui/v3/seasons/new` — Mode B, **Mode A disabled with its reason**, one action, Submit. A season whose round is not written yet: "round 1 is queued" | "the bible is not written yet" | no pack yet; episodes `1..N` listed `missing` |
| loading | A5's reading: a server render; the poll, its endpoint and its failure banner on the page (P7) | the same | the same |
| running n% | the round's job; `n%` is the tab's own `TabProgress` | generation, then the critic pass: 0/2, 1/2, 2/2 | `n/N` packs, then the "season-critic checks" phase (the round view) |
| waiting for you | the round's 2–3 proposals (every master §4.1 field) and the **LOCK gate buttons**: Approve (one per proposal), Revise (notes), Reject | never — tab 2 has no gate (fact 15) | the STORY LOCK screen: the bible; every episode's outline with its version status; the findings and the cascade preview; the demand counts; the tier table; **the gate buttons** |
| waiting for quota ⏳ | the wait's kind and its `retry_at` | the same | the same |
| blocked ⚠ | the wait (failed or reconcile), what failed, **the retry action** (S6) | the same, with the LAST attempt's findings (fact 19) | the same |
| error | the error block — a refused read or a refused POST, with the header intact (fact 28) | the same | the same |
| done ✓ / locked 🔒 | locked: the approved proposal, no gate form | done: the bible, read-only, and `Next` | locked: the bound story, read-only |

**The one primary action per tab** (N18; one element per page carries `data-primary-action`): the intake page's
Submit; the open gate's Approve on tabs 1 and 3 (Revise and Reject are secondary buttons of the same gate); Tab 2's
`Next` — a GET link that posts nothing and never approves (C-N20). A disabled action shows its reason.

**How a disabled Approve renders** (an open CRITICAL; PB-11): the button is `disabled`; every line of
`approve_blockers[]` is shown beside it; the CRITICAL findings are marked in the findings list and the cascade
preview's episodes are named; Revise and Reject stay enabled; the page says the budget attach is checked at Approve
and never before (B5's `[b5-50]`). The same page is what a forged Approve returns (N4).

### Forms — what each posts, and to which route

| Form | Tab | Fields | Posts to in P3/P5 (existing routes) | Posts to in P6 (NR-1's default) | The service call |
|---|---|---|---|---|---|
| Submit | new | mode, idea_line, requested_episode_count, idempotency_key — and, from P6, the two optional hint lists | `POST /ui/v3/intake` (B2's) | `POST /ui/v3/seasons/new` → 303 to the new season's Tab 1 | `story_v3.submit_v3_intake` |
| Approve | 1 | action, activation_id, expected_revision, expected_content_revision, binding_sha256, target_kind + target_id, idempotency_key | A1's decision form | `POST /ui/v3/seasons/{id}/story/decision` | `v3_decision.decide` |
| Revise | 1 | the same, plus one note (key, body) — and, from P6, optional proposal targets | A1's (one note, no targets) | the same endpoint | `decide` |
| Reject | 1 | the same, plus reason | A1's | the same endpoint | `decide` |
| Revise later | 1, 3 | gate, expected_revision, idempotency_key | the reopen form (`v3_api.py:320`) | `POST /ui/v3/seasons/{id}/story/reopen` | `story_v3.reopen_v3_gate` |
| Approve, Reject | 3 | as tab 1's, without a target | A1's | `…/story/decision` | `decide` |
| Revise | 3 | a note per episode, per free-text section and one for the seam; a tier select per editable key | **no route carries it** | `…/story/decision` | `decide` |
| Revise these too | 3 | one note per `invalid_dependents` episode | **no route carries it** | `…/story/decision` | `decide` |
| Retry | 1–3 | job_id | A5's `/recovery/retry` — unchanged in P6 | — | `jobs.retry_failed` |

Every form carries the CSRF token (fact 9) and a page-minted idempotency key (fact 20); every POST handler runs
`require_human_owner` and the owner probe before it reads a field's meaning (fact 18). **A note's target is never taken
from the form**: the wrapper resolves each field's unit from the activation's own `binding_units` (L14, L19).

### Open rulings

#### NR-1 — B6's form endpoints (NEEDS RULING; the default builds while it is open)

**The gap.** §10's waiting-for-you state on tab 3 has no browser-usable route for Revise: the per-episode notes, the
bible-section and seam Revise, the `TIER`-targeted Revise and "Revise these too" all need notes that carry targets;
A1's form carries one target-less note (fact 5); and the JSON route
`POST /v3/seasons/{season_id}/gates/{gate}/decision` (`v3_api.py:111`) is not a form. B5's hand-off says it plainly:
"a form endpoint that carries targets is
B6's route or a ruling — never a change to A1's". The other actions have form routes, but each answers JSON, so a tab
could not re-render a refusal with the operator's text kept.

**The ruling asked.** May B6 add form endpoints — thin wrappers over existing services, in the same human-session +
CSRF class as every shell route — or must every B6 form post only to routes B2–B5 already serve?

**Default while open (P6).** Three endpoints in a new module, `S/review/v3_story_ui.py`, mounted in `build_routers`:
`POST /ui/v3/seasons/new`, `POST /ui/v3/seasons/{season_id}/story/decision` (`gate` is a form field; only
`SEASON_CONCEPT` and `STORY_LOCK` are accepted) and `POST /ui/v3/seasons/{season_id}/story/reopen`. Each one:
`require_human_owner` → the owner probe → the typed command (`V3DecisionCommand.model_validate`, as A1's own form does
at `v3_api.py:198`) → the existing service call → the tab re-rendered (a refusal: the error and the submitted values;
a success: a 303 to the tab). The field → note → target assembly is a pure function. **No new transaction, command,
table or migration**; `S/core/`, `S/review/v3_api.py` and `S/story_v3/` untouched; no route opens a non-readonly
transaction (A5 note §11).

**If ruled "no".** P6 stops at its Revise half with NEEDS RULING — the red tests for the Revise, the tier controls and
"Revise these too" are written, nothing is built for them — and tabs 1 and 3 keep posting to the existing form routes
as P3 and P5 built them. B-T12's "tier controls … and per-episode Revise notes are on tab 3" is then reported as
**not met**, with the ruling cited; the chain's verify holds at its marker until the ruling is recorded.

#### NR-2 — the production app has no story service (NEEDS RULING; the default degrades visibly)

**The gap.** The production composition sets no `story_v3` (fact 2): there, Tab 3 has no read model, and the intake
and reopen commands have no route. The decisions do work there (`v3_decision` is composed).

**Default while open.** B6 composes nothing into production. Its router is built in all three apps and takes
`story_v3=None`: Tab 3's page, the intake form and the reopen forms show a visible NOT_AVAILABLE notice there; Tab 1's
and Tab 2's pages render, because their read models need only B1's store over `services.db`; a decision works. The
report records the gap again, with its closing change.

**For the orchestrator.** Option (A): one wiring row — `story_v3=StoryV3Service(…)` in `production.py`'s `services`
property (`:383-398`), composed the way `build_services` composes it (`compose.py:167-175`) — closes B2's gap and
B5's finding 14 at once. It adds the intake, the reopen and the story-lock read routes to the production app, and B5
was told to record that gap, not fix it;
so only a ruling authorizes B6 to build it. If ruled, it is P7's one listed row, with its own test.

## Packages (one commit each on the build branch; never amend)

Test files are named here; any split or rename is a recorded deviation pinned in the note first. **Targeted tests only
while working; the full suites run ONCE, at the end** ("Test rules"). Every UI case renders the REAL template through
the REAL app route and asserts on what the route returns — never a template rendered by hand, never a snapshot file.

- **P0: the design note.** Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B6-design-note.md` (main
  checkout; not committed) per the header bullet, before any code. Pin everything the build leaves open, cite
  `file:line` at your base, and record in it the anchors swept in Step 0, the handling of each of the twenty-eight
  facts, the P0.5 fix sites and the status of NR-1 and NR-2. No commit; no critique step.
- **P0.5: carry-over** — one commit, `fix(microdrama): b6 p0.5 - carry-over findings`. See "P0.5 — carry-over".
- **P1: the read models for tabs 1 and 2.** A new module `S/review/v3_story_views.py`: pydantic models **outside
  `S/contracts/`** (B5's P12 precedent) and two builders over plain reads, on one `readonly=True` transaction,
  through B1's `StoryV3Store.read` (`store.py:54`). The builders take a store the router builds over `services.db` —
  not the story service's own — so tabs 1 and 2 render wherever B1's table exists (NR-2). `build_script_maker_view`:
  the intake; the current round — `round`, `generation_round`, its 2–3 proposals in slot order with every master §4.1
  field and each `proposal_id`; the effectively approved proposal once LOCK is approved. `build_bible_view`: the
  current bible — titles, the sections in Joey order, locations, characters with tiers, extras roles, the two ledgers,
  `initial_continuity`, `tbd[]`; the promoted profiles beside their keys; the bible job's failure detail when it
  failed. **Every field is present in every state** (no key appears or vanishes — B5's `[b5-45]`), a list is never
  `None`, and nothing is invented: what does not exist yet reads as an explicit "not yet" value. Tests: new
  `X/integration/v3/test_v3_story_views.py` over records written by the real jobs (`b3_support.lock_scope :421`,
  `bible_world :483`, `b4_support.to_plan_one :188`): the round equals the stored record field for field; the
  sections are in `BIBLE_FREE_TEXT_SECTIONS` order; before the round and before the bible, the "not yet" value; a
  promoted profile overrides the embedded tier by key; a tampered row is the store's `Conflict`, never a blank view.
  Re-run: `test_v3_story_lock_view.py` (B5's — untouched, stays green), `test_ui_shell.py`. **No B-T clause — the
  base tabs 1 and 2 are proved on. Lessons L8, L11, L20.**
- **P2: tabs 1–3 in the shell.** The listed rows of `S/review/v3_progress.py`: `_TAB_STAGE_JOBS` gains the
  `story_v3.*` types on rows "1"–"3" **beside** A5's V1/V2 types (A5's matrix stays green); the three story
  denominators of fact 13 (a helper module is fine — the note pins where); `unavailable_reason` is `None` for tabs
  1–3; `_primary_action`'s label and route for tabs 1–3 (fact 14); `_waiting_items`'s `decide_route` for
  `SEASON_CONCEPT` and `STORY_LOCK` → the tab pages. In `S/review/v3_ui.py`, `_POLL_JS` only: the tab link rule for
  tabs 1–3 and the **stale-view** rule; in `S/review/templates/v3_base.html`, line 26 only: the same link rule
  server-side. **The stale view:** a tab body is rendered at GET time; when the poll sees the current tab's `status`,
  `status_reason` or `progress_bp` differ from the rendered ones, the banner says so with a reload link. **It never
  reloads the page by itself** — a half-written note must never be lost. Tests: `X/unit/review/test_v3_tab_vector.py`
  (additions beside A5's cases, plus the listed flips at `:754-755`, `:842` and `:852-855`) —
  `test_tab_1_counts_one_unit_and_only_its_latest_attempt` (also right after a Revise: round k succeeded, round k+1 is
  queued → 0/1), `test_tab_2_counts_the_generation_and_the_critic_call_of_the_current_attempt`,
  `test_tab_3_counts_n_of_n_packs_and_holds_n_n_through_the_critic`,
  `test_later_tabs_stay_indeterminate_before_their_stages`; new `X/integration/v3/test_ui_story_shell.py` through
  the staging app —
  `test_each_of_tabs_1_2_3_links_to_its_own_page_in_every_status`, `test_later_tabs_link_exactly_as_before`,
  `test_every_selector_the_poll_reads_is_on_each_tab_page`,
  `test_each_tab_pages_poll_endpoint_names_the_season_it_rendered`,
  `test_the_served_poll_compares_the_rendered_state_and_never_reloads_by_itself`. Re-run: `test_ui_shell.py`,
  `test_ui_progress_endpoint.py`, `test_a5_at7.py`, `X/unit/api/`. **B-T12 a (running n%) and b — the structural
  half. Lessons S1–S5, N2, N5.**
- **P3: Tab 1 — Script Maker.** A new module `S/review/v3_story_ui.py` holds the router builder, mounted in
  `build_routers` **before** the UI router (facts 1 and 4). Routes: `GET /ui/v3/seasons/new` and
  `GET /ui/v3/seasons/{season_id}/script`. Templates: `v3_intake.html`, `v3_script.html`. Every state of the tab-1
  column.
  The intake page renders Mode A **disabled with its reason** (B2's wording, `v3_api.py:78-80`); its form and the
  gate forms post to the existing routes (fact 5). **A field is shown only if the route it posts to carries it** —
  B2's form route takes no hint (`v3_api.py:256-264`), so the hint fields wait for P6; after a Reject the page
  offers "Revise later" and a link to a new season (OB-14: a fresh idea is a new `submit_v3_intake`). The V3
  Home's empty state gains a "New season" link (one listed row in `v3_home.html`). Tests: new
  `X/integration/v3/test_ui_tab1_script.py` through
  `serve._build_app(world)`, signed in as the season's own owner:
  `test_the_intake_page_disables_mode_a_with_its_reason_and_offers_one_action`,
  `test_a_forged_mode_a_post_is_refused_before_any_write`,
  `test_submit_creates_the_season_and_tab_1_shows_round_1_queued`,
  `test_while_the_round_runs_tab_1_reads_running_at_0_of_1`,
  `test_the_open_gate_shows_every_proposal_and_its_approve_form_is_accepted_by_a1` (post the rendered form's fields
  to A1's route: the decision is recorded, planning is `LOCKED`),
  `test_a_revise_from_the_tab_queues_the_next_round_and_the_tab_does_not_read_100_percent`,
  `test_a_reject_from_the_tab_keeps_the_season_proposed`, `test_revise_later_reopens_a_fresh_activation`,
  `test_a_quota_wait_shows_its_retry_at`, `test_a_failed_round_shows_blocked_its_detail_and_one_retry`,
  `test_blocked_shows_each_kind_with_its_action`, `test_locked_shows_the_approved_proposal_and_no_gate_form`,
  `test_a_foreign_owner_is_not_found_and_no_session_is_redirected`, `test_a_title_with_markup_is_escaped`,
  `test_a_tampered_story_row_renders_the_error_block`. Re-run: `test_v3_lock_decisions.py`,
  `test_v3_reopen_gate.py`, `test_v3_story_views.py`, `test_ui_shell.py`, `test_ui_story_shell.py`. **B-T12 a (tab
  1's states) and d. Lessons N1, N3, N4, S6.**
- **P4: Tab 2 — Bible.** `GET /ui/v3/seasons/{season_id}/bible`; template `v3_bible.html`. Every state of the tab-2
  column. **Its one action is the `Next` link — navigation only, enabled once the stage is done, never a form**
  (C-N20). Tests: new `X/integration/v3/test_ui_tab2_bible.py`: `test_tab_2_is_empty_before_the_bible_is_written`,
  `test_tab_2_counts_0_1_2_as_the_two_calls_settle` (driven through `b3_support.bible_step :467`),
  `test_a_repair_attempt_returns_tab_2_to_0_of_2`, `test_a_quota_wait_shows_its_retry_at`,
  `test_a_failed_bible_shows_the_last_attempts_findings_and_the_retry`,
  `test_blocked_offers_the_retry_and_no_resume`,
  `test_done_shows_the_bible_in_joey_order_with_tiers_and_tbd`,
  `test_tab_2_has_no_form_and_no_decision_anywhere`, `test_tab_2s_next_only_navigates`. Re-run:
  `test_story_v3_bible.py`, `test_ui_tab1_script.py`, `test_ui_story_shell.py`. **B-T12 a (tab 2's states) and b.
  Lessons N5, S7.**
- **P5: Tab 3 — Episodes: the STORY LOCK screen.** `GET /ui/v3/seasons/{season_id}/episode-builder`; template
  `v3_story.html` (includes allowed). The body renders `StoryLockView` as it stands: the bible; every episode's
  outline (synopsis, scenes, cliffhanger, reveals) **with its `version_status`** (C-M5); the season and episode
  findings — **MAJOR and MINOR shown, CRITICAL marked**; the cascade impact preview; the demand counts by kind and
  tier; the tier table; the seam's threads with their derived status; the round and its blast radius while a repair
  or Revise round runs; `cost_forecast` and `image_volume_projection` shown as NOT_AVAILABLE (C's). **Approve at an
  open CRITICAL renders as "How a disabled Approve renders" says.** Approve and Reject post to A1's existing form
  (fact 5); the Revise control waits for P6 and is not rendered yet. A composition without the handler
  (`handler_available` false) says so and shows no gate form. Tests: new `X/integration/v3/test_ui_tab3_story.py`
  over B5's own scenarios (`b5_support.ready`, `lockable_scope`, the recipes of B5's P12 cases):
  `test_tab_3_is_empty_and_lists_1_to_n_as_missing`, `test_planning_reads_n_of_n`,
  `test_each_version_status_is_rendered_from_a_real_round` (`current`, `re_planning`, `superseded`, `missing`),
  `test_a_repair_round_shows_its_blast_radius`,
  `test_the_open_gate_shows_every_element_of_the_story_lock_screen`,
  `test_an_open_critical_disables_approve_and_shows_its_blockers`,
  `test_a_forged_approve_at_an_open_critical_is_refused`,
  `test_reject_then_revise_later_opens_a_fresh_activation`,
  `test_a_failed_member_shows_blocked_with_the_retry`, `test_locked_shows_the_bound_story_and_no_gate_form`,
  `test_a_handlerless_composition_shows_it_and_no_gate_form`,
  `test_the_production_app_shows_what_it_cannot_do`, `test_markup_in_a_finding_is_escaped`. Re-run:
  `test_v3_story_lock_view.py`, `test_v3_story_lock_decisions.py`, `test_ui_tab1_script.py`. **B-T12 a (tab 3's
  states) and c. Lessons L17, L20, N4.**
- **P6: B6's form endpoints (NR-1).** Build **the default** while NR-1 is open: the three endpoints, the pure
  assembly, and every form of tabs 1 and 3 switched to them. The intake form gains its two optional hint fields
  here, passed to the service (`submit_v3_intake` takes them, `commands.py:97-106`); Tab 1's Revise gains its
  optional proposal targets. **Tab 3's Revise** is one form: a note textarea per
  episode, per free-text bible section and one for the seam, and a tier select per editable key (`tiers[]` less the
  unpromoted extras roles, less the key's current tier). Each non-empty field becomes ONE note — `note_key` derived
  from the unit, `body` the typed text, `targets` the unit from the server's `binding_units`; a tier select's body
  is the bare tier value (fact 27). **"Revise these too" is its own form**, one note per `invalid_dependents`
  episode, so a note typed elsewhere can never be left behind. Tests: new
  `X/unit/review/test_v3_story_forms_pure.py` — `test_each_field_becomes_one_note_with_its_own_unit`,
  `test_each_field_resolves_its_own_unit_never_by_position`, `test_a_field_naming_no_unit_is_refused_by_name`,
  `test_an_empty_or_whitespace_only_note_is_refused_not_dropped`,
  `test_a_tier_select_becomes_a_note_whose_body_is_the_bare_tier`,
  `test_two_fields_on_one_unit_become_two_notes`, `test_the_decision_block_plus_the_form_is_a_valid_command`; new
  `X/integration/v3/test_ui_story_forms.py` through the staging app —
  `test_each_endpoint_refuses_no_session_a_missing_csrf_token_and_a_foreign_owner`,
  `test_submit_redirects_to_the_new_seasons_tab_1`, `test_a_hint_typed_at_intake_reaches_the_intake_record`,
  `test_a_double_submitted_submit_creates_one_season`, `test_a_double_submitted_approve_writes_once` (both gates),
  `test_a_double_submitted_revise_enqueues_one_round`, `test_a_double_submitted_reopen_opens_one_activation`,
  `test_a_replayed_post_shows_the_same_page_and_writes_nothing`,
  `test_a_revise_on_episode_k_replans_only_k`, `test_every_typed_note_reaches_its_units_prompt`,
  `test_a_section_note_a_seam_note_a_tier_only_and_a_mixed_revise_each_run_through_the_page`,
  `test_revise_these_too_clears_the_invalid_dependents_and_approve_then_succeeds`,
  `test_a_refused_post_keeps_what_was_typed` (a stale revision, a duplicate key, an open CRITICAL, a Revise with no
  note), `test_a_forged_revise_with_no_note_is_refused`,
  `test_a_forged_tier_is_refused_by_the_service_and_shown` (the current tier; an unpromoted extras role),
  `test_duplicate_note_keys_are_refused_and_shown`, `test_a_forged_mode_a_post_is_refused_before_any_write` (now
  against B6's endpoint), `test_at_an_open_critical_revise_and_reject_stay_usable` (B5's
  `test_with_an_open_critical_a_revise_succeeds_where_approve_is_refused`, through the page). Each earlier UI file's cases that post a form now assert the re-rendered tab. Re-run: every
  B6 UI file, `test_v3_story_lock_decisions.py`, `test_v3_tier_revalidation.py`, `test_v3_revise_round.py`,
  `test_v3_reopen_gate.py`, `test_ui_recovery.py`, `X/unit/api/test_serve_entries.py`, `test_b4_end_to_end.py`,
  `test_b5_end_to_end.py`. **B-T12 a (the tier controls, the per-episode notes, "Revise these too"), d (server-side).
  Lessons N1–N4, L3, L11, L14, L15, L19, L25, L27, L30.**
- **P7: B-T12 end to end, the three apps, the V1 sweep.** Tests only: new `X/integration/v3/test_b6_end_to_end.py`:
  `test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms` (intake page → round 1 → Tab 1 Approve →
  Tab 2 `0/2 … done` and `Next` → Tab 3 `n/N` → the STORY LOCK gate → a Revise on one episode → "Revise these too" where that round leaves an invalid
  dependent (B5's P12 recipe) → Approve → `STORY_LOCKED`; every page asserted at every step, the header agreeing
  with each body; **no scripting**);
  `test_each_tab_renders_each_of_its_states_through_its_real_route` (one case per row of the clause map);
  `test_each_tab_page_has_exactly_one_primary_action`; `test_each_app_serves_every_b6_route` (the staging app,
  `build_services`, and the production app — an https `TestClient`, the season's own owner:
  `_production_app_on :848`'s recipe); `test_no_v1_route_handler_or_template_file_changed` (`git diff --stat`
  against the base names
  only new files and the listed rows); `test_a_v1_page_carries_no_b6_artifact`;
  `test_b_t12_every_clause_is_mapped_to_a_named_test` (B5's `_test_exists` pattern). If NR-2 is ruled (A), the one
  wiring row and its case land here. Re-run: every B6 file and B2–B5's end-to-end files. **B-T12 a, b, c, d — every
  clause named. Lessons N1, N5, L1, L23, L28.**

## P0.5 — carry-over (one commit, before P1)

B4 shipped under "ship and card" with three BLOCKING findings still open after its one fix round and check
(`chains/b4/CHECK.md`, NO-GO; DECISIONS, 28 Nov 03:55Z — cards #566–#568). None is on a data-loss path. They are
backend fixes in B4's modules, and B6 owns no backend transaction — so each is the **smallest diff that meets the
check's sentence**, with a red-then-green test. **Re-verify each anchor at the base first** (they are at B4's shipped
head, which B5 built on) and root-cause from the code at your base: the requirement is the check's sentence, the
default below is where the fix is expected to sit, and the existing tests named stay green **unedited**. Tests: new
`X/integration/v3/test_b4_carry_over.py` and, where the logic is pure,
`X/unit/pipeline/test_b4_carry_over_pure.py`. Re-run after: `test_story_v3_plan_episode.py`,
`test_v3_episode_critic_switch.py`,
`test_v3_episode_critic.py`, `test_v3_episode_join.py`, `test_b4_end_to_end.py`, `test_story_v3_propose.py`,
`test_v3_lock_decisions.py`, `test_b2_carry_over.py`, `X/unit/pipeline/`, and B2's, B3's and B5's end-to-end files
(B5's whole path runs through both modules). If a fix changes a signature a contract test pins,
`X/contract/core/test_core_public_surface.py` joins the re-run list (B5's finding 18).

1. **The critic must not submit after its switch is off** (CHECK `plan_episode.py:409`). Today `critic_frozen`
   (`:416-418`) is true whenever this attempt's critic call was frozen by an earlier dispatch, and the handler then
   calls `step.ensure` (`:437`); a call frozen but never accepted by the gateway — a connection failure left it
   `NOT_FOUND` — is SUBMITTED there, although the switch now reads off. **Requirement:** with the switch off, the next
   dispatch starts no provider work. A frozen `NOT_FOUND` invocation is settled, not re-submitted: the job completes
   as an off-switch dispatch does (no critic verdict, nothing of the critic's written), and no later recovery pass
   submits that call. **Default fix:** at the critic dispatch, tell "frozen and accepted" (in flight — poll and settle
   it, exactly as B4's fix round built it) from "frozen and never accepted" (off-switch: skip `ensure`, leave the
   invocation unsubmitted and settle it by a means A0 already provides — never a new flag or a new write), by the
   gateway's recorded accept. **Red:** the switch is on; the critic call's submission fails at the gateway (the
   invocation is frozen and never accepted, and the job is parked or re-queued — how it comes to be dispatched again
   for the same attempt is part of the red test's setup, root-caused at your base); the switch is turned off; the job's
   next dispatch submits the critic call (the fake gateway records an accept for it). **Green:** no accept for that
   call, the job completes with the pack written and no critic verdict, and a recovery pass afterwards submits nothing
   for it. **Controls, unedited:**
   `test_v3_episode_critic_switch.py::test_a_critic_call_in_flight_is_settled_when_the_switch_is_turned_off`, and
   `test_b3_carry_over.py::test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result`
   (with the switch ON, a never-accepted call is still submitted exactly once).
2. **A whitespace-only Chinese line retries the translation, not the episode** (CHECK `episode_critic.py:367`).
   Today rule 4 reads a whitespace-only text as missing (CRITICAL `episode_line_text_missing`, `:357-372`); the
   finding blocks, so the loop sets `architect = None` (`plan_episode.py:471-472`) and the next attempt re-runs the
   architect —
   although the architect's result is valid and only the translator's line is blank. **Requirement:** a
   translation-only failure is repaired on the SAME architect result (B4's brief, its accepted default): no second
   architect call, a fresh translation call, and the blank line is never persisted. **Default fix:** the loop keeps
   `architect` when every blocking finding of the attempt is a line-text finding whose only missing field is
   `text_zh`; any other blocking finding still discards the architect result. The deterministic rule does not change.
   **Red:** the translator's first answer carries one whitespace-only ZH line → today a second ARCHITECT invocation is
   frozen. **Green:** exactly one architect invocation, a second translation invocation on the same architect result,
   the pack persisted from the second and nothing from the first, and the repair consumes one of the two repair rounds.
   **Controls, unedited:** `test_v3_episode_critic.py::test_a_whitespace_only_text_is_a_missing_text`,
   `test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted`, and
   B4's other translation-only cases. A whitespace-only TH or EN line stays the architect's — still a full rewrite. If
   B4's assembly shows the translator REPLACES the English text, record in the note whether EN is translation-side.
3. **"Proposal I" and "Proposal 2" with identical bodies are duplicates** (CHECK `propose.py:178`). B4's fix set a
   standalone Roman numeral aside in the TITLE's comparison shape, but an Arabic ordinal is kept, so the two titles
   get different shapes and the pair passes as distinct — the base refused it. **Requirement:** titles that differ only
   by a slot ordinal are one option, whichever numeral writes it. **Default fix:** in the title's comparison shape a
   standalone ordinal token — Roman (`I`, `II`, `III`) or Arabic (`1`, `2`, `3`; a Thai digit by value) — is slot
   decoration and set aside alike; the BODY's digits are not touched (B4's P0.5 item 2 keeps meaning digits). **Red:**
   identical bodies titled `Proposal I` and `Proposal 2` land today. **Green:** refused as "not materially distinct".
   **Controls, unedited:**
   `X/unit/pipeline/test_b2_carry_over_pure.py::test_an_optional_roman_ordinal_never_makes_one_story_two_options`,
   `test_b2_carry_over.py::test_an_untitled_twin_of_a_roman_titled_proposal_is_refused_as_one_story`, B2's
   `[slot-number]` twin case and
   B4's meaning-digit cases (`0`/`10 survivors`); and two proposals whose titles differ by a word stay distinct.

**B5's check leftovers.** At Step 0, if `chains/b5/CHECK.md` exists and its first line is `VERDICT: NO-GO`, every
`[BLOCKING]` finding it lists is P0.5's too — in the same commit or one each
(`fix(microdrama): b6 p0.5 - b5 carry-over findings`), each with a red-then-green test in
`X/integration/v3/test_b5_carry_over.py`. **If one would
need a new backend transaction or a migration, do not build it: list it in the report and the final message under
NEEDS RULING** and continue with the rest. If `CHECK.md` does not exist, or reads `VERDICT: GO`, there is no B5
carry-over — say so in the report. Its lessons are L35 onward either way.

Cards #566–#568 track the three for the record (filed by the orchestrator); the build fixes them here.

## B-T12 clause → package map (the report restates this with file :: case)

| B-T12 clause | Package |
|---|---|
| a. Tabs 1–3 with real routes and templates | P3 (Tab 1 and the intake page), P4 (Tab 2), P5 (Tab 3), P7 (all three apps) |
| a. each state in §10 — empty | P3, P4, P5 |
| a. — loading (A5's reading) | P2, P7 |
| a. — running n%, with §10's denominators | P2, P3, P4, P5 |
| a. — waiting for you | P3 (Tab 1), P5 (Tab 3); Tab 2 never — P4 |
| a. — waiting for quota, with `retry_at` | P3, P4, P5 |
| a. — blocked, with the retry action | P3, P4, P5 |
| a. — error | P3, P4, P5 (a refused read); P6 (a refused POST) |
| a. — done ✓ / locked 🔒 | P3 (locked), P4 (done), P5 (locked) |
| a. — the tier controls (a `TIER`-targeted Revise; OB-13) | P6 |
| a. — per-episode Revise notes on tab 3 | P6 |
| a. — "Revise these too" (phase-B §5.5) | P6 |
| a. — per-pack version status during a round (C-M5) | P5 |
| a. — the season-critic blast radius while a repair round runs (C-M2) | P5 |
| b. at most one primary action per tab (N18) | P2 (structural), P7 |
| b. tab 2's is `Next`, navigation only (C-N20) | P4, P7 |
| c. per-pack version status on tab 3 (C-M5) | P5, P7 |
| d. a disabled Mode A with its reason | P3 (rendered; refused by B2's route), P6 (refused by B6's endpoint), P7 |

A clause whose package waits on an open ruling is named as waiting, never mapped to a missing test.

## Lessons — explicit checks for B6's own surfaces

Each is a **requirement** on B6's own surfaces with the test that proves it. **L1–L34 carry B5's list forward**
(`b5-build-REPORT.md`, "The lessons table — L1–L34"); where a lesson names a backend surface B6 does not have, the row
says so and the report repeats it. **S1–S8 are the shell's own review** (`chains/a5/REVIEW.md`, `CHECK.md`): B6 edits
A5's modules, so each of those traps can reopen. **N1–N5 are this brief's.** B2's–B5's own code paths are not fixed
here — their open items are cards, except P0.5's.

| # | Source — what was found | B6's requirement | Proof → package |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | **See N1.** | `X/unit/api/test_serve_entries.py` (61 routes, 30 V3); `test_b6_end_to_end.py` :: `test_each_app_serves_every_b6_route` → P3–P7 |
| L2 | B2 review `handlers.py:648` — calls never settled | Not B6's surface: B6 makes no LLM call. Its one neighbour is P0.5 item 1 | P0.5 → say so in the report |
| L3 | B2 review `commands.py:281` — resubmission created twice | **See N3.** | P6 |
| L4 | B2 review `core/jobs.py:1552` — Retry reused a dead generation's call ids | Not B6's code: a tab's Retry posts A5's route, and the bound factories are B2–B5's. B6 proves the form carries the failed job's id and that one click yields one replacement | `test_ui_tab1_script.py` :: `test_a_failed_round_shows_blocked_its_detail_and_one_retry` → P3 |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | Not B6's surface (B6 calls no `finish_in`) | — |
| L6 | B2 review `handlers.py:645` — no admission fence | Not B6's surface (B6 has no handler) | — |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | Not B6's surface (B6 renders no prompt) | — |
| L8 | B2 review `handlers.py:661` — the critic's corpus was always `None` | **Every tab renders the real record.** Tabs 1 and 2 read the sealed store through `StoryV3Store.read` (the hash is re-verified on read); Tab 3 reads B5's model. Nothing is rendered from a job's stale copy; what does not exist yet is an explicit "not yet", never a blank and never an invented value | `test_v3_story_views.py` (field for field against the stored record; the tampered-row case) → P1 |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions | Not B6's surface | — |
| L10 | B2 review `test_story_v3_propose.py:489` (a card) — a crash test with no settled result | Not B6's surface | — |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | B6's wrappers build their commands through the typed models (`V3DecisionCommand.model_validate`, as A1's own form does at `v3_api.py:198`); the assembly that feeds them is a pure function; no hand-built dict reaches a service. B2's `:239` site stays a card | `X/unit/review/test_v3_story_forms_pure.py` :: `test_the_decision_block_plus_the_form_is_a_valid_command` → P6 |
| L12 | B2 fix2 F2 — settle before the fence refuses | Not B6's surface | — |
| L13 | B2 fix2 F3 — a mock read the operator's free text | Not B6's surface (no mock reads what an operator types) | — |
| L14 | B2 fix2 F4 — compare substance, not ids or labels | A note's target is resolved from the server's `binding_units` by the field's own unit — never taken from the form, never by position: two episodes' textareas can never swap | `test_v3_story_forms_pure.py` :: `test_each_field_resolves_its_own_unit_never_by_position` → P6 |
| L15 | B2 fix2 F5 — **no operator note is dropped silently** | **See N2.** | P2, P6 |
| L16 | B2 fix2 F6 — one pin, one call id, the same bytes | Not B6's surface | — |
| L17 | B3 review `lock_gate.py:212` — a pin against a registry the production app never seeded | B6's analogue: the production app is a first-class case. It serves B6's pages, and what it cannot do there is said on the page (NR-2) | `test_ui_tab3_story.py` :: `test_the_production_app_shows_what_it_cannot_do` → P5; `test_each_app_serves_every_b6_route` → P7 |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | Not B6's surface | — |
| L19 | B3 review `tiers.py:222` — an ambiguous key | A form field that names no unit of the activation is refused BY NAME before anything is posted; a tier field for an unpromoted extras role is refused by B5's code and shown | `test_v3_story_forms_pure.py` :: `test_a_field_naming_no_unit_is_refused_by_name`; `test_ui_story_forms.py` :: `test_a_forged_tier_is_refused_by_the_service_and_shown` → P6 |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | A tab body never infers from the planning state: `version_status` and the round come from B5's model, the blocked state from A5's waits, the approved proposal from the effective approval | `test_ui_tab3_story.py` :: `test_each_version_status_is_rendered_from_a_real_round` → P5; `test_v3_story_views.py` → P1 |
| L21 | B3 report findings 5 and 9 — random job order; `BLOCKED (failed)` needs a work id | B6's tests reach each state through the real surfaces (`b3_support`, `b4_support`, `b5_support`) and read waits through `planning_waits`; no state is seeded by editing a projection row | every B6 UI file |
| L22 | B3's fix round and check | Fixed by B4's P0.6 before B5's base; nothing of B6's | — |
| L23 | B3 review `lock_gate.py:212` (fix 1) — registered wherever a route reaches it | **See L17 and N1.** | `test_b6_end_to_end.py` :: `test_each_app_serves_every_b6_route` → P7 |
| L24 | B3 review `handlers.py:681` (fix 2) | Not B6's surface | — |
| L25 | B3 review `tiers.py:222` (fix 3) — duplicates before any write | Two fields can never mint one note key (the key derives from the unit); the wrappers refuse a duplicate before the service, and STORY LOCK's own refusal (`test_duplicate_note_keys_are_refused_before_anything_commits`) is reached and shown when a forged POST carries one | `test_ui_story_forms.py` :: `test_duplicate_note_keys_are_refused_and_shown` → P6 |
| L26 | B3 review `bible.py:799` (fix 4) | Not B6's surface | — |
| L27 | B3's fix round — the mutation-check discipline | Each guard B6 adds is reverted **alone** on a copy and its test goes red — at least: the owner probe on each page, the CSRF check on each endpoint, the latest-attempt acceptance rule of each denominator, the stale-view banner's no-reload, the target resolution by unit | the report's "Mutation checks" table → P2, P3, P5, P6 |
| L28 | B3's fix round — three traps on the production app | Mirrored in B6's production case: an https `TestClient`, the season's own owner, an unseeded registry inside a `pytest.MonkeyPatch.context()` | `test_b6_end_to_end.py` → P7 |
| L29 | B4's check `plan_episode.py:409` — work started after its own switch was off | **P0.5 item 1.** On B6's surfaces no tab action dispatches, resumes or fabricates work (S7) | P0.5; `test_ui_tab2_bible.py` :: `test_blocked_offers_the_retry_and_no_resume` → P4 |
| L30 | B4's check `episode_critic.py:367` — a whitespace-only line | **P0.5 item 2.** On B6's surfaces a whitespace-only note is never a note: refused visibly, the text kept | P0.5; `test_v3_story_forms_pure.py` :: `test_an_empty_or_whitespace_only_note_is_refused_not_dropped` → P6 |
| L31 | B4's check `propose.py:178` — two identical bodies passed on a title ordinal | **P0.5 item 3.** Does not apply to B6's surfaces: Tab 1 shows each proposal's own stored title and body and ranks nothing | P0.5 → say so in the report |
| L32–L34 | B3's check — `world.py:407`, `handlers.py:131`, `bible_critic.py:539` | Fixed by B4's P0.6; not B6's surfaces (L34's reading on B6 is L19) | — |
| L35+ | **B5's review, fix round and check** — `chains/b5/REVIEW.md`, `FIX1_FINAL.md`, `CHECK.md` | They did not exist at brief time. At Step 0 read them and **mirror every lesson they add on B6's own surfaces as a requirement with a test**, listing each in the report's lessons table as L35 onward. If `CHECK.md` ends NO-GO, its open BLOCKING findings are P0.5's | → the packages they touch |
| S1 | A5 review `v3_ui.py:42` — the poll read its endpoint from `<body>`, the template put it on a `<div>`: every V3 page exited before polling | Every `data-*` attribute a B6 script or template rule reads is asserted present, with its value, by a test that renders the real template through the real route; and every selector in `_POLL_JS` after B6's edit resolves on each tab page | `test_ui_story_shell.py` :: `test_every_selector_the_poll_reads_is_on_each_tab_page` → P2 |
| S2 | A5 review `v3_ui.py:65` — a successful poll left links, icons and lists stale | B6's edit keeps `applyTab` covering every header element it covered; a tab body's staleness is DECLARED by the banner, never implied fresh | `test_ui_story_shell.py` :: `test_the_served_poll_compares_the_rendered_state_and_never_reloads_by_itself` → P2 |
| S3 | A5 review `v3_ui.py:171` — the endpoint ignored the episode the page rendered | Every B6 page's poll endpoint names exactly the season (and the selected episode) the page rendered | `test_ui_story_shell.py` :: `test_each_tab_pages_poll_endpoint_names_the_season_it_rendered` → P2 |
| S4 | A5 review `v3_base.html:24` — a disabled tab link dropped the selected episode | B6's header-link rule for tabs 1–3 leaves tabs 5–9's untouched: `test_ui_shell.py` :: `test_disabled_tab_links_keep_the_selected_episode` stays green **unedited** | P2's re-run list |
| S5 | A5 review `v3_progress.py:595` — every tab got its whole track's progress | B6's rows give each of tabs 1–3 only its own stage (fact 13): a finished proposal round paints nothing on tabs 2 and 3; a finished bible paints nothing on tab 1 | `test_v3_tab_vector.py` (the story rows) → P2 |
| S6 | A5 review `v3_ui.py:239` and its check — blocked work with no action | A tab's blocked state names the unit and carries an action for each kind it can act on: `BLOCKED_FAILED` → the Retry form; `BLOCKED_RECONCILE` → the link to Recovery; a `CANCELLED` (stale) job → its cause and the words that it has no Retry (B5's finding 2's class — recorded, not invented) | `test_ui_tab1_script.py` :: `test_blocked_shows_each_kind_with_its_action` → P3, P4, P5 |
| S7 | A5 review `v3_ui.py:334` — a fabricated worker lease | B6 adds no action that dispatches or resumes work; the only work-starting actions are the existing commands | `test_ui_tab2_bible.py` :: `test_blocked_offers_the_retry_and_no_resume` → P4 |
| S8 | A5 review `contracts/v3.py:410` — new payloads outside the contract registry | B6 adds no contract: its view models live outside `S/contracts/` (B5's P12 precedent) and `make contracts-check` stays 146 / 118 / 190 | the gates, after every package |
| N1 | **Every new route is wired into the staging app** (DECISIONS, 25 Nov 17:10Z; fact 1) | B6's router is appended in `build_routers` only; `S/api/serve.py` is expected **unedited** (`_build_app` already calls `build_components`, `:86`) — if it needs an edit, it is a listed row with the reason. A route that exists in `build_services` but not in the staging app is the B2 defect again | `test_the_staging_apps_route_set_is_exactly_b2s` (61 routes, 30 V3); `test_each_app_serves_every_b6_route` → P3–P7 |
| N2 | **No operator input is dropped silently** (ruling F5, 24 Nov 17:58Z; L15) | Every field a B6 form asks for reaches the command it names, or is refused by name: a typed note reaches its unit's prompt; an empty or whitespace-only note is refused, never skipped; a refused POST re-renders the typed text; a hint typed at intake reaches the intake record; "Revise these too" is its own form, so a typed note can never be left behind; the stale-view banner never reloads over a half-written note | `test_ui_story_forms.py` :: `test_every_typed_note_reaches_its_units_prompt`, `::test_a_refused_post_keeps_what_was_typed`, `::test_a_hint_typed_at_intake_reaches_the_intake_record`; `test_v3_story_forms_pure.py` :: `test_an_empty_or_whitespace_only_note_is_refused_not_dropped`; `test_ui_story_shell.py` :: `test_the_served_poll_compares_the_rendered_state_and_never_reloads_by_itself` → P2, P6 |
| N3 | **Forms are idempotent on a double submit** (L3) | Every form that mints a command carries a page-minted `idempotency_key`; a double-click, a refresh or a replayed POST writes once and shows the post-command page; the Retry yields one replacement | `test_ui_story_forms.py` :: `test_a_double_submitted_approve_writes_once` (both gates), `::test_a_double_submitted_submit_creates_one_season`, `::test_a_double_submitted_revise_enqueues_one_round`, `::test_a_double_submitted_reopen_opens_one_activation` → P6; the Retry → P3 (L4) |
| N4 | **A disabled action is disabled server-side too** | Mode A: disabled in the intake page AND refused before any write on a forged POST. Approve at an open CRITICAL: disabled in the template AND refused by the Approve callback on a forged POST. A tier: the current tier is not offered AND `apply_tier_update` refuses it, an unpromoted extras role likewise. A gate form with no open activation is not rendered AND its stale POST is refused. A Revise with no note: refused before posting AND by the command model | `test_ui_tab1_script.py` :: `test_a_forged_mode_a_post_is_refused_before_any_write` → P3; `test_ui_tab3_story.py` :: `test_a_forged_approve_at_an_open_critical_is_refused` → P5; `test_ui_story_forms.py` :: `test_a_forged_revise_with_no_note_is_refused`, `::test_a_forged_tier_is_refused_by_the_service_and_shown` → P6 |
| N5 | **At most one primary action per tab** (N18; C-N20) | Structural in the vector (one `TabPrimaryAction`) and in each template: exactly one element carries `data-primary-action` per page — the intake's Submit; the open gate's Approve (Revise and Reject are secondary buttons of the same gate); Tab 2's `Next`, a GET link that posts nothing | `test_b6_end_to_end.py` :: `test_each_tab_page_has_exactly_one_primary_action`; `test_ui_tab2_bible.py` :: `test_tab_2s_next_only_navigates` → P4, P7 |

The anchors in the **Source** column are the reviews' own, at the heads they reviewed — they locate the finding, not
your base.

## Not in B6 (do not start these)

- **Any new backend transaction, command, migration or LLM step.** The decision, the intake and the reopen are A1's,
  B2's and B5's transactions; B6 only calls them. A view that seems to need a write is `NEEDS RULING`.
- **The extension branch (B7)** — §20 "Deferred after the pilot", OB-12: `create_extension`, the extension-aware
  STORY LOCK branch, migration B-5, B-T11 and `reopen_v3_gate`'s extension-scope entry. **`replace_v3_intake`**
  (OB-14) and **the standalone `edit_tier`** (OB-13): the tab-3 tier controls invoke only the `TIER`-targeted Revise.
  No tab shows an extension scope.
- **Tabs 4–10 and Launch work screens** (C–G): they keep A5's unavailable marker and A1's decision screen. **The
  step-4 cost forecast and the image-volume projection** are C's: Tab 3 shows them as NOT_AVAILABLE and computes
  nothing.
- **A client framework, inline scripts, WebSocket or server-sent events.** The poll is A5's; B6's only script change
  is the one inside `_POLL_JS`.
- **V1's UI**: no V1 route, handler or template file; the V1 wizard (`S/review/intake.py`) is unchanged and creates
  only V1 seasons. Mode A stays disabled — live trend research is not B6's.
- **B2's, B4's and B5's open items beyond P0.5**: the production composition's missing `StoryV3Service` (NR-2 —
  record, do not fix unless ruled), B2's `v3_api.py:239` card, a job CANCELLED for stale content having no Retry
  (B5's finding 2), the read model as a generated contract (B5's pending item 6), a `blocked` round state (item 26),
  the lane's mock planning no prop (finding 15). Each is a finding or a card, never a B6 fix.
- **An edit to B5's read model.** A field Tab 3 needs and `StoryLockView` lacks is a finding that names the field —
  `NEEDS RULING` if the tab cannot meet a §10 state without it.
- Also not B6's: any edit to `LOCK-ORDER.md`, `S/core/`, `S/contracts/`, an applied migration byte or a registered
  prompt text.

## Migrations

**None.** The tail at the base is B1's 0080–0083 and B5's 0084; B-5 is cut with the extension branch (B7's).
Re-audit the tail at your base and record it in the report. **If B6 seems to need a migration, or a generated
contract changes (`make contracts-check` no longer 146 / 118 / 190), stop with NEEDS RULING**: report it, say it in
the final message, build nothing further on it. Do not renumber, do not allocate, do not edit any applied migration
byte.

## Shared surfaces (every edit listed in the report under "Shared-registry edits")

- **No `LOCK-ORDER.md` edits.** B6 opens no transaction that is not `readonly=True`: every page and every POST's
  final read is a display read, and every write is the existing service's own transaction. No tracer registry entry
  (A5 note §11).
- **A5's modules — the listed rows** (each strictly additive unless named):
  - `S/review/v3_progress.py` — `_TAB_STAGE_JOBS` rows "1"–"3" (the story types beside the V1/V2 types); the story
    denominators (fact 13); `unavailable` for tabs 1–3 (`:663-666`); `_primary_action`'s label and route for tabs
    1–3 (`:693-745`); `_waiting_items`'s `decide_route` for the two gates (`:611-614`). **Not edited:** the rule order
    (`:641-661`), `_TAB_DONE_AT`, `_TAB_GATE`, `_TAB_LABELS`, `_TRACK_OF_TAB` and every episode-tab path.
  - `S/review/v3_ui.py` — `_POLL_JS` and its docstring only (the tab link rule for tabs 1–3; the stale-view banner).
    No handler changes.
  - `S/review/templates/v3_base.html` — line 26 only (the tab link rule for tabs 1–3). `v3_home.html` — the "New
    season" link in its empty state. No other A5 template is edited; V1's `base.html` never.
  - `S/api/compose.py` — one `routers.append(build_v3_story_ui_router(…))` in `build_routers`, **before** the UI
    router (fact 4), taking `services.story_v3` and `services.v3_decision`. `S/api/serve.py` and
    `S/pipeline/production.py` — expected **unedited** (NR-2's default); if either needs an edit, it is a listed row
    with the reason.
  - **New files:** `S/review/v3_story_views.py`, `S/review/v3_story_ui.py`, a denominator helper if the note pins
    one, and the templates `v3_intake.html`, `v3_script.html`, `v3_bible.html`, `v3_story.html` (with their
    includes).
  - **P0.5's sites (backend, smallest diff):** `S/story_v3/plan_episode.py`, `S/story_v3/episode_critic.py`,
    `S/story_v3/propose.py`, and B5's check leftovers where they sit.
  - **Expected untouched:** `S/review/v3_api.py` (A1's and B2's routes), `S/review/api.py`, `S/review/render.py`,
    `S/core/`, `S/contracts/`, `S/llm/`, `S/workers/`, `S/pipeline/`, `S/story_v3/` beyond P0.5 (B5's
    `story_lock_view.py`, `story_lock.py` and `commands.py` included), the prompt modules, `tests/lock_tracer.py`.
    If one needs an edit it is a listed row with the reason — and for `S/review/v3_api.py`, `S/core/` or
    `S/contracts/` it is a stop: NEEDS RULING.
- **Shared test files** (additions beside existing cases — never a weakening; each a listed row):
  - `X/unit/api/test_serve_entries.py` — `B2_HEAD_ROUTES` gains B6's routes with the package that adds them; after
    P6 the count is 30 V3 of 61; the test's docstring says so.
  - `X/integration/v3/test_b4_end_to_end.py:164-168` and `X/integration/v3/test_b5_end_to_end.py:210-214` — the
    literal V3 count follows the set (their docstrings say why).
  - `X/unit/review/test_v3_tab_vector.py` — `test_matrix`'s F assertion (`:754-755`) narrows to tabs 4–10 and
    Launch; `test_every_tab_carries_the_unavailable_marker_in_phase_a` (`:842`) narrows the same way and takes the
    name of what it now proves; the open gate's `/gates/` route pin (`:852-855`) keeps tabs 4, 10 and launch and
    names tab 3's page; `test_unopened_tabs_show_no_progress_from_other_stages` (`:922`) and
    `test_done_and_current_tabs_show_their_own_stages_progress` (`test_v3_tab_vector.py:970`) keep their words for the V1 job types and
    gain the story rows beside them. **Never a deletion, a skip or a weakened assertion.**
  - `X/integration/v3/test_ui_shell.py` — `test_unavailable_tabs_show_a_reason_and_no_enabled_gate_action`
    (`:395-401`) is expected green **unedited** (tabs 4–10 still carry the marker, and Home carries no decision
    form); if it flips, it is a listed row with the reason. `test_disabled_tab_links_keep_the_selected_episode`
    (`:376`) must stay green unedited (S4).
  - A5's other suites — `test_ui_progress_endpoint.py`, `test_ui_recovery.py`, `test_ui_costs.py`,
    `test_ui_amendments.py`, `test_a5_at7.py` — stay green unedited; a `decide_route` pin that names `/gates/` for one
    of the two B gates is the one expected flip (a listed row).
  - B2's–B5's suites stay green unedited beyond P0.5's listed rows.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b6-tabs`, branch `feat/b6-tabs`, created by the launcher from the shipped
`feat/b5-lock` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. The launcher symlinks `microdrama/.venv` (→
  `/root/AIVORA/drama-box/microdrama/.venv`); if it is missing, create that symlink and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits (`wip/b6-p<N>-red`), recorded
  without moving HEAD (B3's form: a temporary index built from HEAD plus the test files, committed with
  `git commit-tree` onto the scratch branch and `git update-ref`) or on the scratch branch itself.
- **Change only files under `microdrama/`.** The note and the report live in the main checkout and are not committed.
- **Resume:** write `b6-build-REPORT.md` first, with a "Resume here" section, and update it before every commit. If it
  exists, resume from it. The report is `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b6-build-REPORT.md`
  (the main checkout's `v3-workflow/`); you do not commit it, the note or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on a scratch branch,
  **never a stash**. Record the exact node ids. A test added after its fix is already in the tree is proved red
  against a pristine export, not by reverting files: `mkdir -p /tmp/claude-0/b6-basetemp/head && git archive HEAD
  microdrama/src microdrama/migrations microdrama/contracts microdrama/deployment microdrama/evidence | tar -x -C
  /tmp/claude-0/b6-basetemp/head`, copy the final test files in, then pytest with
  `-o pythonpath=/tmp/claude-0/b6-basetemp/head/microdrama/src`. **A red line is behavioural** — a failing assertion
  or a wrong outcome, never an `ImportError` or an `AttributeError` for a symbol the base lacks; where the base has
  no entry point at all, say so beside the red line. A new page's red on the base is its route's `404` (B5's P12
  precedent).
- **Real routes and templates (B-T12).** Every UI case builds an app and drives it with `TestClient`: the staging
  app `serve._build_app(world)` wherever B2–B5's jobs write the records, `build_services` +
  `create_app(build_components(…))` otherwise. It signs in through `/auth/login` as the season's **own** owner
  (`test_b5_end_to_end._owners_client :294-313`, `b3_support.staging_app :396`), reads the CSRF token from the cookie
  and posts each form with it. It asserts on what the route returns — elements by their `data-*` attributes and their
  text, A5's style (`test_ui_shell.py:233-238`) — never on whole-page bytes, never against a stored snapshot, and
  never by rendering a template with hand-built context. **A form is proved by posting its rendered fields.** The
  pure assembly is unit-tested in `X/unit/review/`.
- **While working:** only the targeted tests — the new tests named above plus the test files of the code you touched
  (each package's re-run list). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (each command under 10 minutes; split by file if one
  directory still exceeds it), then `tests/integration/pipeline`, then **the whole of `tests/integration/v3`** (fact
  25), then `tests/contract`, then `make lint` + `make contracts-check`. (`tests/integration/persistence` and the
  four other integration directories are the chain's verify — B6 owns no migration.) Do not run the full `make check`
  or the pilots: **the chain's verify runs them for you** — its list is every offline `make check` target, split by
  directory, plus `make v3-pilot` and V1 `make pilot` (phase-B §11: "`make check` + V1 `make pilot` green at every
  gate").
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under the network guard). The
  offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and `--basetemp=/tmp/claude-0/b6-basetemp` (an absolute path). No
  interactive pytest flags. `make lint` before every commit (unmasked — never `make lint | tail`). `make
  contracts-check` after every package that touches a model.
- **Gates through `make`, never through a pipe.** `microdrama` is imported from `src` through pytest's `pythonpath`
  and the Makefile's `PYTHONPATH := src` — a bare `.venv/bin/python -m microdrama.contracts.build --check` fails with
  `ModuleNotFoundError` while every test is green. Run `make contracts-check` / `make lint` as the Makefile defines
  them, redirect to a file, and state a gate passed only from its own output line ("…; OK", "All checks passed!") —
  never from `$?` after a pipe (that is `tail`'s status).
- **Host lessons from the B2–B5 builds (24–29 Nov), all measured on this host:** chain at most ~45 minutes of batches
  per background command, each batch its own log and a one-line summary (`rc`, seconds, pytest's last line). A
  background batch in a headless build cannot be awaited by ending the turn — block on its process (`tail
  --pid=<pid> -f /dev/null` under a `timeout`, repeated while it returns 124); no sleep or until loops. Give each
  `systemd-run` unit a recognisable `--unit=b6-*` prefix and start no batch while one of yours is still active (a
  stray unit trips the next batch's test database). Pass targeted test files to pytest in the suite's own
  alphabetical order. A 300 s per-test timeout under host load is a load flake until the same file passes solo — but
  a failure that repeats in the full directory is order-dependent, not load (fact 25): find what leaks.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests alike.** No B6 test calls
  `claude`, ai-route or the network. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b6-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- **the ruling status of NR-1 and NR-2 at Step 0** (ruled, citing the line, or open and the default built) and of
  every default this brief names;
- red and green lines with exact node ids;
- **the B-T12 clause → test map** — every clause, each naming its file and cases (a clause whose package waits on an
  open ruling is named as waiting, never mapped to a missing test);
- **the tabs as built** — every route, template and form, the service each element calls, how a disabled Approve
  renders, and the three denominators with their mechanism;
- **the P0.5 table** — each finding: its red line on the base, its fix, its green test; and B5's check leftovers (or
  "none", with the reason);
- **the three apps** — what each serves, and what the production app shows it cannot do;
- **the lessons table — L1–L35+, S1–S8, N1–N5** — each check's test (or its "does not apply");
- **Design-note edits** — every place the build pinned something the note left open, each ruling-dependent default,
  and every anchor you fixed in the note;
- **Hand-off seam points for C1**, each with `file:line`: how a tab page, a form wrapper and a tab-table row are
  added (C's tab 4 follows the same shape), the header link rule and the route-set pins;
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's line refs (Step 0), and the handling of each of the twenty-eight
  facts;
- deviations; findings (anything B6 needs from the spec, the notes or B1's–B5's builds that they lack);
- **Pending-ruling items** (expected: NR-1 and NR-2 while open; the §10 route names; anything the note left open —
  none other unless a stop was hit);
- "Resume here".

Top marker when done (its own line within the report's first 12): `B6: ALL PACKAGES DONE`. Write it only when every
package is done; with a package stopped under NEEDS RULING the first line names the package and the ruling instead.
**The chain's verify holds at its first command (the marker grep) while any package is stopped** — it proceeds only
when the ruling is recorded in `DECISIONS.md` or the note and the stopped package has landed. If NR-1 is ruled "no",
P6 is complete as ruled (its Revise half is not built by ruling and its red tests are recorded): the marker is
written, and the report's first content lines name B-T12's unmet clause with the ruling cited.
Final message: one line per package (commit and what it proved), then the final test counts.


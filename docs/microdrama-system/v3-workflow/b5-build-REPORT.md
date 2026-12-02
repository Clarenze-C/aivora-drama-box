# B5 build report — the season critic, the demand list, `StoryLockBindingV3`, finalization, the STORY LOCK handler and `reopen_v3_gate`

B5: ALL PACKAGES DONE

Every package of B5 is committed on `feat/b5-lock` — HEAD `644c96f` (P13 `c2e81e7` and five test-only follow-ups); the
worktree is clean. Nothing waits on a ruling: OR-1..OR-5 are RULED (below). The end-of-build sweep is green — **5,866
passed, 0 failed, 0 skipped** — and the gates on the final tree read "All checks passed!" and "146 schemas, 118 valid and
190 invalid examples; OK". The report's cross sections are complete: the clause maps with B-T6's split, S1–S5, the B5-5
boundary and the repair membership, the lessons L1–L34, the provenance chain, the twenty-six facts, the hand-off seam
points for B6 and C, the LOCK-ORDER proposal and the shared-registry edits.

Base: `73cd50e5e1ad51bef71a2c45a5f2496c82b6c1f2` — the launcher's head (the shipped `feat/b4-episode` head: B4's P8 `8ebf1c8` +
its fix round `73cd50e`). Worktree `/root/AIVORA/drama-box/.scratch/b5-lock`, branch `feat/b5-lock`.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`. Session 1 started 27 Nov 2026 ~22:50Z.

## Resume here

- **State (final, 29 Nov 2026 00:40Z): DONE — there is nothing to resume.** HEAD `644c96f` on `feat/b5-lock`, the worktree clean,
  the marker written above. The chain's verify runs next (`chains/b5.toml`: the marker grep, `make lint`, `make contracts-check`,
  `tests/unit`, the complete `tests/integration`, `tests/contract`, `make v3-pilot`, V1 `make pilot`). This build's own sweep
  ("The end-of-build sweep") ran everything except the two pilots. If a later session must act on a verify red: the gates go
  through `make` ([[drama-box-gates-through-make]]), a fix is a new commit (never amend), and the notes below still describe the
  tooling (`run.sh`, `red.sh`, `mut.sh`, `wip.sh`, `sweep.sh`, `sweep_plan.py`, `waitfor.sh` under `/tmp/claude-0/b5-work/`).
  The report and the note live in the main checkout's `v3-workflow/` and are NOT committed; the note's pins are `[b5-1]`–`[b5-52]`
  (P13 pins none).
- **The blocks below are the build's history, newest first — superseded, kept for their tooling notes.**
- **State (29 Nov 00:15Z — ALL 13 PACKAGES COMMITTED; THE SWEEP'S FIVE REQUIRED SUITES ARE GREEN; THE INSURANCE CHAIN IS
  RUNNING).** HEAD `644c96f` on `feat/b5-lock`: P13 `c2e81e7` and five test-only follow-ups — `262f854` (the reconciler twins'
  recovered-provenance assertion), `a7afe36` (stale words in two B4 files), `757dbef` (B4's B-T5 source-scan guard names the one
  importer of the compatibility reader — the sweep's first red), `430eb16` (P10's tier file: the writing case owns its scope — the
  sweep's second red, an alphabetical node order exposed an order-dependent pair), `644c96f` (A3's `JobService.enqueue` surface pin
  gains `lock_approval` — the sweep's third red, the row P9's re-run list omitted). The production code is that of `d3134df`
  throughout. Each red's file was re-run green after its fix (`sw-v31-2b` 15, `sw-v34-23b` 2 + `sw-v34-23c` 13, `sw-contract1-1b`
  11). **Sweep so far:** unit 13 batches 3,484; pipeline 3 batches 53; v3 24 batches green after the re-runs; persistence 1 batch
  169; contract 1 batch green after the re-run (505 + the pin file). **Running:** the insurance chain `/tmp/claude-0/b5-work/sweep-x/spec-x-1.txt`
  (llm_gateway, validation, scaffold, script_maker — 5 batches; `sw-x1-1` 103 and `sw-x1-2` 26 passed so far). **Still owed:**
  read the rest of that chain; `make lint` + `make contracts-check` on `644c96f` (record their own output lines); write "## The
  end-of-build sweep" at `<!-- APPEND-CROSS-SECTIONS-HERE -->`; the Status table's P13 row and the top status; the marker
  `B5: ALL PACKAGES DONE` (its own line in the first 12); the final message (one line per package, then the test counts).
- **State (session 6, 20:15Z — P13's tests WRITTEN and GREEN in the worktree, not committed; red commit `wip/b5-p13-red`
  `7f2eb1e`).** Three test files are P13's: `X/integration/v3/test_b5_end_to_end.py` (new — 14 tests: the whole unscripted path
  through the staging app's own calls with 24 episodes; STORY LOCK Approve by the staging route + the w03 cadence with a V1
  positive control; Reject → reopen → Revise → Approve by the routes; the held prop through the validated boundary; a worker
  rebuilt after every cycle mid-repair; the reconciler twins `[season-critic|bible-revision]`; the production app's tier-only
  Revise over an unseeded registry — built on the STAGING clock (`_production_app_on`: production's default clock is the
  system clock, so its jobs are not runnable by a fake-clock worker); the five clause maps + the OB-3 oracle check;
  `p13-all` 14 passed in 269 s), `X/integration/v3/test_v3_revise_round.py` (+ `test_death_mid_chain_resumes_the_round`,
  P11's owed L10 case — green `p13-gap-a4`) and `X/integration/v3/test_lock_order.py` (+ the Revise-decision and the
  scoped-bible-round conformance chains, P11's owed B-T6 m rows — `p13-gap-b` 2 passed). **Chain `p13_chain.sh` launched
  20:15Z**: reds on earlier exports (`p13-r1` on the P12 export with the whole test tree; `p13-r2` on the P9 export; `p13-r3`
  on the P10 export), green (`p13-g1`, `p13-g2`), the gates, the knob `B5_E2E_MUTATION` (`no-critic-handler`,
  `no-profile-handler`, `no-bible-handler`) and three source mutations on copies (`production.py` unseeded;
  `story_lock.py` creating no episode; `episode_assembly.py` skipping a prop). **Still owed for P13:** read the chain;
  the END-OF-BUILD SWEEP (below); the report's cross sections at `<!-- APPEND-CROSS-SECTIONS-HERE -->` (the clause → test
  maps restated with file :: case, the B-T6 re-proof map, the STORY LOCK transaction table S1–S5 with mutation checks, the
  B5-5 boundary and repair-membership cases, the lessons table L1–L31, the provenance chain, the read model, the migration
  tail, the contracts line, the hand-off seam points for B6 and C, the LOCK-ORDER proposals, the shared-registry edits, the
  twenty-six facts' handling, deviations, the pending-ruling items); the note's P13 pins; the commit; the top marker.
- **State (session 6, 19:45Z — P1–P12 COMMITTED — superseded by the line above).** P12 `d3134df` is on `feat/b5-lock`; the worktree is clean. **Continue
  with P13** (B-T7..B-T10 end to end + the V1-unchanged sweep), then the report's cross sections at
  `<!-- APPEND-CROSS-SECTIONS-HERE -->` and the top marker.
  - **P13's plan (decided, not yet written):** new `X/integration/v3/test_b5_end_to_end.py` — (1) the staging app's own
    path unscripted with 24 episodes: intake by route → LOCK Approve by route → bible → 24 episodes → the season critic →
    promotion → finalization (`PLANNED`, one open activation), the route set = `B2_HEAD_ROUTES` (54/23), the read route
    `200`, all 24 packs fully renderable (B-T7 a), the call kinds B2–B5 each answered by its own mock; (2) STORY LOCK
    Approve by the staging route → N rows + `STORY_LOCKED`, then A6b's w03 cadence tick leaves exactly N rows (a V1
    positive control beside it — `test_discriminator.py::test_scheduler_selectors_exclude_v3_seasons` is the model);
    (3) Reject → reopen → Revise → Approve by the routes on a fresh activation, prior decisions preserved (B-T10 g);
    (4) a worker rebuilt after every cycle mid-repair reaches finalization, no call twice; (5) the reconciler twins for
    B5's two call kinds (L18/L24); (6) the production app's tier-only STORY LOCK Revise pins prompts the production build
    registered (L23/L28: the staging world built with `register_b5_prompts` no-op'd, planned to 23 episodes, THEN the
    production app built, then the rest); (7) `B_T7_CLAUSES`..`B_T10_CLAUSES`, `B_T6_JOIN_CLAUSES` + the re-proof map,
    every named test existing; (8) the autouse-oracle check over B5's eleven modules.
  - **P11's recorded "not done" items to close in P13:** `test_death_mid_chain_resumes_the_round` (L10 on the plan
    member's completion) and `test_lock_order.py`'s scoped-bible completion and Revise-decision chains (B-T6 m). The
    scoped-bible job's replacement Retry stays a card (not in the brief's lists).
  - **B4's end-to-end route pin** is a listed row since P12 (its V3 count 22 → 23): `test_b4_end_to_end.py` imports
    `B2_HEAD_ROUTES`, which now carries B5's one read route.
  - **Host plan for the sweep** stands in "Test rules" (split `tests/unit` by directory; `tests/integration` by
    directory; each command under 10 minutes; `p11_k_*.txt` hold split expressions).
  - **Tooling note of this session:** `wip.sh` re-points an existing `wip/*` branch (it is `update-ref`); `red.sh` copies
    the worktree's MODIFIED + UNTRACKED test files over the export, so a listed row in an EXISTING test file travels with
    the red run only while it is uncommitted.
- **State (session 6, from 28 Nov 18:00Z — P12 IN THE WORKTREE, not committed — superseded).** P11 `ec9449d` is on `feat/b5-lock`.
  Session 5's first P12 pass (16:42–16:58Z) was found half-run and unrecorded: its red was recorded on the FOUR-case file
  (`wip/b5-p12-red` `bc2a5b0`) and its green FAILED on five lines. Session 6 read every failure: three were SOURCE faults, none a
  test fault — (1) `p12_src.py`'s anchor put the read route into `build_v3_amendment_router` (A4's router, over A4's service),
  so the staging app did not serve it at all; it is now in `build_v3_story_router` (`review/v3_api.py`); (2)(3) two
  `BlastRadiusView(...)` calls passed positional args to a pydantic model (`TypeError` on every non-idle round) — and two were
  B4's end-to-end route pin, green again unedited once the route is served. Session 6 then EXTENDED the package against the
  brief's P12 list: `_round` reads a round's identity through its cause chain (the critic continuation and the promotion that END
  a repair/Revise round still name their round; `replanning_now` = the episodes taken on, `deferred` = the undecided ceiling while
  the chain advances, empty once it stopped); the seam threads' `status` on the view is the DERIVED one (PB-12); `_view` became
  `_get` — every case reads the ROUTE (a behavioural red on the base's 404); a golden-shape contract (`_GOLDEN`: every field of
  every model by name and type, read from the models and walked over every payload of the file). Ten cases now (the four +
  the repair round's blast radius through its whole length; `invalid_dependents` and "Revise these too" through the route; the
  impact preview; the golden shape; `handler_available=false` over a composition with an empty gate registry; a mislabelled seam
  thread). **Red commit of the FINAL files: `wip/b5-p12-red` `535095b`.** Chain `p12_chain2.sh` (red `p12f-a..e`, green
  `p12f-g1..g5`, lint, contracts) was launched at 18:20Z; its lines are in `summary.txt`, the chain's own in `p12_chain2.out`.
  **Still owed for P12:** read that chain's results; mutations (owner probe, blockers preview, the cause walk, the derived seam
  status, `invalid_dependents`, the impact preview); the re-run list (`tests/unit/api`; `test_b3_end_to_end.py` +
  `test_b4_end_to_end.py`; `test_v3_story_lock_decisions.py`); the note pins (`[b5-44]`+); the report section; the commit.
- **State (session 5, P1–P11 committed).** P11 `ec9449d` is on `feat/b5-lock`. **Continue with P12** (the Tab 3 read
  model), then P13.
  - **P12 is STAGED and partly in the worktree (not committed, not run):**
    - IN the worktree, untracked: `S/story_v3/story_lock_view.py` (the typed models and `build_story_lock_view` — lint-clean,
      imports OK; NOT imported by anything yet; it was deliberately left out of P11's commit).
    - OUTSIDE the worktree, under `/tmp/claude-0/b5-work/p12/`: `p12_src.py` (an asserted edit script: `StoryV3Service.story_lock_view`
      in `commands.py`; the ONE read route `GET /v3/seasons/{season_id}/story-lock` in `review/v3_api.py::build_v3_story_router`;
      the route-set pins in `X/unit/api/test_serve_entries.py` — 54 routes, 23 V3) and `test_v3_story_lock_view.py` (four
      drafted cases: the route owner/stranger/no-session + "waiting for you" fields + the golden shape + a foreign target refused
      + a real JSON Revise assembled from the payload + the round's blast radius + after the round a new activation + Approve →
      `STORY_LOCKED`; two blocked views (`blocked_by="llm"` and `"promoted_speaker"`); the view before planning completes).
      The test imports the read model LAZILY so its red on the P11 export is behavioural (the route answers 404 there).
    - **P12's order:** apply `p12_src.py`, copy the test file in, `ruff check --fix` + `ruff format`; the WIP red commit
      (`wip.sh wip/b5-p12-red …`); red on HEAD (two batches); green (three); the re-run list (`tests/unit/api`,
      `test_b3_end_to_end.py test_b4_end_to_end.py`, `test_v3_story_lock_decisions.py`); `make lint`, `make contracts-check`;
      mutations (the owner probe in the service method; the blockers preview); the note pins (`[b5-44]`+), the report section
      (the read model's fields, where the route is served), the commit.
    - **Design points already made in the staged module (pin them in the note):** the models are plain `ContractModel`s
      outside `S/contracts/`; the full view when `finalization.current_binding` resolves, else a PARTIAL view (what exists:
      episodes so far with `version_status` `missing`; `binding_units` empty; `demands` null); `version_status` =
      `re_planning` (a live plan job), else `superseded` (the pack's version is not the one the current binding document
      names), else `current`; `round.state` has a fourth value `planning` for the initial round besides `idle` / `repair` /
      `revise`; `approve_blockers` mirrors the callback's (a)–(c) and never (d); `invalid_dependents` = the episodes of
      CRITICAL `continuity-dependent` findings; `impact_preview` = `rules.impact_preview_episodes` over the over-cap finding;
      `episode_number` on a finding = a `pack` target whose ref is digits.
  - **P13 is not started.** Its own list stands in the brief; the host plan for its sweep is in "Test rules" (split
    `tests/unit` by directory; `tests/integration` by directory; each command under 10 minutes — `test_story_v3_season_critic.py`
    + `test_v3_season_join.py` together exceed it (≈20 s per test): split by name; `p11_k_*.txt` hold the expressions used).
  - **A tooling fault to remember:** a chain's `red()` wrapper must not `shift` before reading its base (the fourth P11 pass's
    red wrapper did, and ran four empty exports — `ModuleNotFoundError`, not reds). The fifth pass is the proof.
  - **Test-authoring lessons of P11 (each cost a batch):** the frozen request text is the gateway request's JSON body — the
    rendered prompt is under `"prompt"`; a job row read before a round ran has no `outcome` (re-read it); a script record needs
    `record.state = "DONE"` before its result settles; a direct handler call raises `LlmWait` where the runtime maps it; B4's
    `claim` is plan-typed (`b5_support` has none for the bible job — `test_v3_revise_round.py::_claim_bible`); a renumbered
    re-plan yields TWO CRITICALs for one stale recap.
- **State (session 5, P1–P10 committed — superseded; its notes stand).** P10 `c38ea15` is on `feat/b5-lock`. **Continue with P11** (the Revise-round chain: the noted-pack cases and the scoped `story_v3.bible` round — OR-3 A's prompt is registered since P2), then P12, P13.
  - **P11's staged work (session 5, OUTSIDE the worktree — not applied, not run):** `/tmp/claude-0/b5-work/p11/` — `bible_revision.py` (the scoped round: `load_scoped_round`, `revise_candidates`, `revision_call`, `run_scoped_round`), `p11_src_a.py` (an asserted edit script: installs that module; `BibleStepInput` gains `revision_approval_event_id` + B4's pair with a both-or-neither validator; `revise_round` gains `next_bible_round`, `enqueue_scoped_bible`, `after_scoped_bible`, `BIBLE_JOB_TYPE`; `bible.py` — the generation pin names `story_v3.bible_revision` when the carrier is present, the handler's scoped branch (lazy imports: `bible_revision` imports `bible`), `complete_bible`'s scoped join branch; `story_lock._revise` enqueues the scoped bible job as the round's first member) and `test_v3_revise_round.py` (seven noted-pack cases drafted: only k; the note reaches only its episode's prompt; demand ids stable; the invalid dependent reported → Revise these too → Approve; adjacent episodes in order; a failed member and its Retry; a cancelled member). **Still owed for P11:** run `p11_src_a.py` and lint; red-prove the seven pack cases against the P9 export (`BASE=a0c8934 ./red.sh …` — their behaviour landed with P10's pack chain) and the scoped cases against the P10 export; write the scoped cases (one bible-section Revise; one seam Revise — a SCRIPTED revision output whose threads differ; a sections-plus-packs round: the bible member first; the revision call's clauses: an invalid output is a new attempt with a new `logical_call_id`, `QUOTA_5H` → `WAITING_QUOTA` with `retry_at`, a provider-reason refusal → `WAITING_PROVIDER`, a stale-fence result refused with nothing written and no continuation, the OB-3 oracle, a completed scoped-bible job never finished twice, death at the commit boundary replaying the settled output once); `test_death_mid_chain_resumes_the_round`; the re-run list; mutation checks (the note filter, the merge's named refusals, the scoped join); `test_lock_order.py`'s scoped-bible and Revise-decision chains.
  - **P11 design decisions made while staging (to pin in the note):** a scoped completion re-seals BOTH documents as B3's bundle (the bible at v+1 even for a seam-only Revise — its content byte-identical — so every bible version is named by exactly one completion with exactly one seam version, and B4's `seam_for_bible_version` rule 1 always resolves); a targeted seam's threads keep the status the current seam stands with (the status is DERIVED — never the model's), a new thread opens; a returned section no note named, a duplicate, an empty body or a missing noted section is a named refusal (an invalid content attempt); the scoped job's round is `next_bible_round` (one past the highest round any `story_v3.bible` job of the scope carries); the members after the bible carry no provenance pair (the bible job itself names the version).
  - **A test-authoring lesson that cost a debug probe:** `support.composed(world)` builds a NEW gateway each time — a script registered on one pair's gateway does not reach a second pair's runtime. Script and run on the same pair (`run_revise_round(…, runtime=runtime)`).
- **State (session 5, P1–P9 committed — superseded; its notes stand).** P9 `a0c8934` is on `feat/b5-lock`. **Continue with P10** (tier revalidation — `apply_tier_update`, the `TIER`-targeted Revise, the mixed round), then P11, P12, P13.
  - **The plan decided for P10/P11 (not yet written in the note):** P10 builds `tiers.apply_tier_update` AND the Revise callback's round producers for the NOTED PACKS (the decision enqueues the round's first member; the ONE join, B4's `episode_join.continue_round`, carries the rest and the terminal `human-revise` critic) — because P10's mixed tier-plus-pack round needs them. `season_join.enqueue_repair_member` is generalised additively (an `origin`, an authorized set, the revision carrier, the bible-provenance pair) so ONE producer serves both rounds; `episode_join._enqueue_season_critic`'s payload moves into a helper the decision transaction can call for a tier-only round. P11 adds the scoped `story_v3.bible` round (OR-3 A's prompt already registered in P2: the generation pin `prompt_ref` names `story_v3.bible_revision` when the job carries the carrier; `resolve_bible_prompts`/`_pinned_text` accept it), the bible member ahead of the packs in the same join, and the seam. P11's noted-pack cases must be RED-PROVEN ON THE P9 EXPORT (`{sha}`) — in P10's red run — because their behaviour lands with P10.
  - **The demotion refusal as decided (to pin in the note as `[b5-35]` and to list under Pending-ruling items):** the promotion validation re-run — a demotion to `EXTRA` of a character that meets a promotion trigger (`tiers.meets_triggers(tiers.count_appearances(packs, demand_id))`: any line, ≥2 episodes, ≥2 recognisable scenes) is refused (N22: a speaker is at least SUPPORTING); the demand derivation and the season critic's deterministic checks are re-run BEFORE any write and a `DemandListError` or a NEW CRITICAL refuses the decision. The as-built derivation mints a voice for every speaker and an identity for every character whatever the tier, so a refusal read off the derivation alone would be vacuous.
  - **Facts for the Revise callback:** `lock_authority = inputs.bible.lock_authority`; the intake ref is B2's formula off the `proposals` record (`ProposalRoundV3.intake_record_id/intake_version/intake_content_sha256`, `lock_gate.py:202`); the generation round is `GenerationRoundStore(db).current(tx, scope)`; `_enqueue_member` never reads `ctx` (pass `None` from the decision); a `PlanEpisodeStepInput` seed's own episode must be one of its authorized set.
- **State (session 5, P1–P8 committed — superseded; its tooling notes stand).** P8 `7dfb315` is on `feat/b5-lock`. Session 4 (28 Nov, to 10:08Z) built P8 and
  died on the provider's 429 before its commit and before it wrote this section; session 5 verified its tree as it stood
  (the whole decisions file, the reopen file and the handler-availability file green; one test fixed — its provenance
  comparison named a plain tuple against a `RecordRef`; the provenance mutation's stub fixed to take a positional
  argument), added the two L27 mutations the brief names that it lacked (the owner probe, the stale-revision refusal)
  and committed it. **Continue with P9** (the CD7 seam, OR-1 A), then P10..P13 in the brief's order.
  - **P9's drafts (session 4, OUTSIDE the worktree — not applied, not verified):** `/tmp/claude-0/b5-work/p9_src.py`
    (an asserted edit script: `LockApproval` + `_prove_lock_approval` and the `lock_approval` keyword in
    `S/core/jobs.py::enqueue`; `GateBinding.lock_approval` handed over at A1's step 8 in `S/core/v3_gates.py`; and
    `_enqueue_casting` + the `cd7` probe in the STORY LOCK Approve) and `/tmp/claude-0/b5-work/p9_tests.py` (four cases
    to append to `test_v3_story_lock_decisions.py`: the work id, the post-Approve fence with admission through the
    composed runtime, the refusals of a fence one ahead without this decision's own context). Still owed for P9: the
    `cd7` fault point in `test_each_fault_point_rolls_back_everything`, the no-stub case (no `cast_v3.*` job), the
    re-run list (`X/unit/workers/`, `test_fence.py`) and A1's and A3's suites green UNEDITED.
  - **P10 and P11 extend P8's `_revise`** — the fail-closed `B5-ROUND-MEMBERS` `NotAvailable` line — and add S2's
    Revise replay and S3's Revise success to `test_v3_story_lock_decisions.py`.
  - **Tooling added in session 5:** `waitfor.sh '<pgrep -f pattern with a [b]racket>' [timeout]` blocks on one process
    (no sleep). Shell tip: the cwd flips between the worktree root and `microdrama/` — start commands with an absolute
    `cd`.
- **State (session 3, P1–P7 committed — superseded by session 5; its decisions stand).** P7 `f46c90c` is on `feat/b5-lock` (session 2 died on the provider's 429 at P7's
  re-run list; its log dir held the batches). Continue with **P8** (the STORY LOCK handler), then P9..P13 in the brief's
  order.
  - **In the worktree, UNCOMMITTED and P8's:** `S/story_v3/story_lock.py` (drafted: `binding()` with the extension
    refusal and `unit_index`, `conditions()`, `on_decision`, the full Approve, the Revise validation `parse_revise`, and a
    FAIL-CLOSED `NotAvailable` stub marked `B5-ROUND-MEMBERS` that P10 and P11 replace) and one added function in
    `S/story_v3/finalization.py` (`document_binding_sha256`). P8's test helpers are drafted OUTSIDE the worktree:
    `/tmp/claude-0/b5-work/p8/test_v3_story_lock_decisions.py` (header, fixtures, Approve, S1, S2, S4) and
    `/tmp/claude-0/b5-work/b5_support_p8.py` (to append to `b5_support.py`; add `holds` and `approved` to the oracle
    fixture's tuple there).
  - **Planned for P8:** the registration `story_lock.register_story_lock_handler(registry, tracks, jobs, db, clock=)` right
    after each of the three `build_b2_gate_registry(...)` sites (`world.py`, `api/compose.py`, `pipeline/production.py` —
    the last builds its registry inline); `commands.py::_reopen_action` made gate-aware; S3's Revise-success and S2's
    Revise replay land with P10/P11 (a Revise can succeed only once its round members exist); the count-vs-binding mismatch
    is refused by `binding()` first and the callback's own line is exercised directly.
  - **Chain scripts:** the finished-unit hand-off must name the unit `b5-run-<name>.scope` (systemd appends `.scope`);
    `p7_final_chain.sh` is the pattern. The B3 row `test_the_promoted_profile_completes_through_the_seam` now pins
    `round_join`.
- **State (session 2, P1–P6 committed — superseded by session 3; its decisions stand).** P1 `09a301e`, P2 `93c2ca0`, P3 `489b76a`, P4 `ea9be40`, P5 `b0fc6cd`, P6 `fd009f1` and the fix
  `093bd3a` are on
  `feat/b5-lock`; the worktree is clean after them. Continue with **P7** (the continuation joins), then P8..P13 in
  the brief's order.
  - **The fix commit `093bd3a` (PB-13's catch is for a newly promoted SPEAKER — see its section):** applied before P7;
    P3's and P5's tests adjusted; `season_rules._speaks` is the rule's new half.
  - **Decided at P6 that later packages rely on:** `season_critic.build_season_critic_handler(db=, jobs=, step=, clock=,
    tracks=, fault=)`; `season_critic.complete_season_critic(db, *, jobs, clock, store, ctx, payload, llm_findings, standing,
    attempt, tracks, fault)` — the critic's D5 completion (`#2a` → fence → `#4` → `#5` → the report → the read-back), its
    continuation is P7's; `season_critic.critic_request(tx, store, payload, *, attempt, previous_findings)` → `(standing,
    FrozenLlmCall)`; `llm_season_findings(output, standing)`; `critic_call_id`; `enqueue_critic_replacement` /
    `bind_critic_replacement`. `S/story_v3/season_join.py` is P7's (committed `f46c90c`; see its section's "Hand-off seam points"). Test tools: `b5_support.composed(world)` (the
    staging worker's two calls WITH the critic — `b4.composed_plan` now leaves the critic out), `critic_world`,
    `planned(world, db, idea=)`, `failed_critic` (module-scoped), `claim_critic`, `enqueue_critic`, `fail_the_critic`.
- **Decided at P5 that later packages rely on:** `finalization.load_finalization_inputs(tx, store, scope)` → `FinalizationInputs`
    (the read phase); `finalization.finalize_in(tx, *, tracks, store, inputs, track, now, correlation_id, opened_by_job, fault)` on the
    completing handler's transaction (the caller holds `#2a` + `#4` and has finished its own job through `finish_in`) → a facts dict
    (`advanced`, `binding_version`, `binding_sha256`, `season_report_version`, …); `finalization.current_binding(...)` is what the
    handler's `binding()` answers; `record_lock_approval` / `resolve_approved_story_lock`; `FinalizationRefused(Conflict)`. Test tools:
    `b5_support.ready` (module-scoped: one database + a planned-and-reported season) and `b5_support.fin` (an OPEN transaction holding
    `#2a` + `#4`, rolled back at teardown — `.run()`, `.relock()`, `.inputs()`, `.state()`); `b5_support.finalize_committed(db, world,
    season_id, *, fault=, inputs=)`. `run.sh` / `mut.sh` / `red.sh` take `B5_SKIP="<finished unit>"` so a chain's next batch is not
    refused by the previous `--scope` unit's lingering moment.
  - **Decided at P4:** `demand_list.derive_demand_list(*, scope, bible, packs, tiers, keys)` takes B3's effective tier
    table and the key index `demand_list.key_index_from_wires(scope, bible_wire, pack_wires)` (read from the STORED model
    outputs — `b5_support.stored_outputs(db, season_id, prefix)` / `b5_support.key_index(season)`); it returns
    `list[LogicalDemandV3]`; `demand_list_record(scope, version, demands, now)` seals the record; `demand_counts`.
    **The proof-prop flag has no typed source in the V3 records** — built fail-safe (every used prop is a proof prop);
    a ruling is pending ("Pending-ruling items" 10).
- **Decided at P3 that later packages rely on:** `season_rules.critique_season(*, bible, packs, seam,
  episode_count, effective_tiers=None)` folds the chain itself; `revalidate_forward(*, bible, packs, earliest,
  effective_tiers=None)` → `continuity-dependent` findings; `next_repair_member(completed=, ceiling=, invalidated=,
  episode_count=)` → `RepairDecision(member|critic|over_cap)`; `over_cap_finding(ceiling=, preview=)` and
  `impact_preview_episodes(evidence)`; `season_report_findings(findings)` → `CriticFindingV3`. Three readings need the
  orchestrator's confirmation ("Pending-ruling items" 7–9): the escalation rule's form, the `recap_source` pin read
  apart in the season re-check, and PB-13's catch at CRITICAL. Test tools: `mut.sh` (one mutation on a copy);
  `errs.py <log> [substr] [--full]` prints a failed section's E lines. The report's package sections are appended
  at the `<!-- APPEND-PACKAGE-SECTIONS-HERE -->` marker (before the cross-cutting sections).
- **Decided at P2 that later packages rely on:** the season critic's finding target is TYPED (`kind` ∈ episode | debt | character |
  section | seam_thread, `ref`, `episode_number`) — P6 validates it by name; the critic prompt's render is
  `prompts_b5.render_season_critic_prompt(text, SeasonCriticPromptInputs(proposal, bible, packs, seam, names, previous_findings))`;
  the revision's is `render_bible_revision_prompt(text, BibleRevisionPromptInputs(notes, sections, seam, previous_findings))` with
  `RevisionNoteText(note_key, body, sections, seam)`; B5's test helpers are `X/integration/v3/b5_support.py` (`canon` — one planned
  24-episode season for read-only cases; `planned(world, db, idea=, count=)`; `ALL_CALL_PINS`; the autouse OB-3 oracle).
- **If a later session takes over:** read this section, then "Status", then the package you resume. The report and the note live in the
  main checkout's `v3-workflow/` and are NOT committed. Every batch's log is in `/tmp/claude-0/b5-work/` (`summary.txt` is the one-line
  index; `<name>.log`; `xml/<name>.xml`); the red exports are under `/tmp/claude-0/b5-basetemp/`.
- **Tooling (`/tmp/claude-0/b5-work/`):** `run.sh <name> <pytest targets…>` — one batch under `systemd-run --scope -p CPUQuota=45%
  --unit=b5-run-<name>`, bounded by `timeout -s INT -k 60 ${B5_LIMIT:-560}`, log `<name>.log`, prints `rc=… seconds=… :: <pytest's last
  line>` into `summary.txt`; it REFUSES (exit 75) while any `b5-run-*` unit is active. `red.sh <tag> <targets…>` — the same batch against a
  pristine `git archive` export of `$BASE` (default HEAD) with the worktree's current test files copied over it and
  `-o pythonpath=<export>/microdrama/src`; it prints the export's `microdrama.__file__` and writes `red-<tag>.log`. `wip.sh <branch>
  <message> <paths…>` — a scratch-branch commit from HEAD plus the paths (temporary index + `commit-tree` + `update-ref`), HEAD unmoved,
  no stash. **No `rm`, no stash, nothing pushed, merged, amended or restarted.** Always `git -C <worktree root> …` with root-relative
  pathspecs (a shell left inside `microdrama/` makes `microdrama/…` pathspecs miss).
- **Wait on a background batch** (anything that may exceed ~9 minutes) with `run_in_background` and an explicit `timeout`, then
  `timeout 570 tail --pid="$(pgrep -f 'junitxml=/tmp/claude-0/b5-work/xm[l]/<name>.xml' | head -1)" -f /dev/null`, repeated while it
  returns 124. The bracket keeps the pattern from matching the waiting shell.
- **Authoring lessons of session 1 (P1's DDL test, each caught before the commit):** `pg_trigger.tgtype` has a ROW bit (1) beside
  BEFORE 2 / INSERT 4 / DELETE 8 / UPDATE 16 / TRUNCATE 32; a unique index is entered BEFORE the FK triggers run, so an FK-refusal case
  must name a different parent than a row that already exists; and bit constants named `insert`/`update` shadowed the test's own SQL
  variable — name test locals for what they are.

## Status

| Package | Commit | What it proved |
|---|---|---|
| P1 — migration 0084 (B-6), the lock-approval provenance table | `09a301e` | 0083's as-shipped shape; 18 applied-head sites + `EXPECTED_TABLES`; the populated upgrade from an already populated 0083 database applies only 0084 and changes nothing; the direct-SQL DDL cases; persistence directory 169 passed |
| P2 — the prompts, the pin, the mocks, the dispatch, the registration | `93c2ca0` | two prompts registered `owner_package='B5'` in all three compositions (OR-3 A's `story_v3.bible_revision` included); the OB-3 oracle, the framing, one-pass substitution, the bound by construction; the lane's two mocks and dispatch entries; the pin on B4's terminal continuation (B4's two absence pins flipped); 27 new tests (7 red behavioural, 22 by the missing module on a pristine export of `09a301e`); re-run list 82 + 93 green |
| P3 — the deterministic season rules and closure revalidation (pure) | `489b76a` | §6.2 as pure rules over typed effects (the wardrobe day's two halves as one tracked rule; a seam thread's status derived, its label never read); the §6.1 re-check through B4's critic (its listed row: the defaulted `effective_tiers`); `revalidate_forward`; the repair membership (OR-4 A) and the pinned preview grammar; 37 new tests over scenario-built records incl. the four model-refused defects at the validated boundary with no pack row; re-run 80 green; 9 mutation checks each red
| P4 — the demand list | `ea9be40` | pure; the key index from the stored model outputs; the promotion merge; one voice per speaker; identity coverage; OB-4 per (demand, light state); the two-way check as named errors; 12 new tests with a second walk as the oracle (no entry point on the base); re-run 21 green; 9 mutation checks each red |
| P5 — the binding, finalization and the provenance resolver | `b0fc6cd` | the pure binding over the member preimage (PB-9 verified before sealing); finalization inline on the caller's transaction — the post-promotion re-validation persisted in a new season-report version and BOUND, the demand list, the binding, `BIBLE → PLANNED` on the initial finalization only, the activation after the advance; the provenance write and the resolver across same-fence versions; 15 new tests + the two A1V10 pins (17 green); re-run 80 green; 5 mutation checks each red |
| P6 — the `story_v3.season_critic` handler | `fd009f1` | two phases (B5-5): the read phase with the pin by its pinned version and every LLM target validated by name; the content-attempt ladder outside any completion transaction; the D5 completion (`#2a` → fence → `#4` → `#5` → the report); the replacement retry bound in both compositions; 26 new tests + the lock-order conformance and its negative control; re-run list 563 green; 4 mutation checks each red |
| **fix** — PB-13's catch is for a newly promoted SPEAKER | `093bd3a` | the P3 rule narrowed to B-T8 e's wording: a promoted role that SPEAKS with no psychology entry is CRITICAL, a promoted presence that only appears keeps B4's MAJOR; P3's test gains the speaking episode, P5's speaks the role in episode 5; red on the pre-fix source (2 failed), 38 green, 1 mutation red |
| P7 — the continuation joins | `f46c90c` | what the critic's completion continues with (repair round, promotions, finalization; the automatic budget from persisted rounds); the promotion caller with the bible's producing round through provenance; the promote fan-in with `#4` only when it may finalize; the ONE join's automatic-repair stopping decision (OR-4 A); 23 new tests, all red on the base (22 behavioural, 1 with no entry point there); 9 mutation checks each red — one exposed a blind positive control, rebuilt; B4's join tests green unedited (45) |
| P8 — the STORY LOCK handler, `reopen_v3_gate` at STORY LOCK, registration | `7dfb315` | the handler in A1's real decision transaction in all three compositions: Approve's blockers, the two independently derived counts, the binding rows and the in-transaction read-back, the provenance row; the Revise refusals (every note targeted; the tier encoding; duplicate note keys); Reject; `reopen_v3_gate` gate-aware with the owner probe above the track lock; 26 new tests + 3 reopen cases + 2 tracer chains and their negative control, all red on the base (the gate answers `NOT_AVAILABLE` there); re-run list 364 green; 11 mutation checks each red |
| P9 — the CD7 seam (OR-1 A) | `a0c8934` | the ruling's one authorized seam edit: `JobService.enqueue` admits a fence one ahead only through the live lock-APPROVE decision's own context, proven against the transaction's own rows; A1 hands the callback that context; the Approve enqueues one `cast_v3.enter_casting` job — fenced at the post-Approve revision and admitted through normal worker admission — only while C's type is registered; the fourth crash point; 5 new tests + the `cd7` fault point + the tracer chain, red on the base (4 behavioural lines, 1 control); A1's and A3's suites green UNEDITED (670) and `make v3-pilot` 8 stages; 4 mutation checks each red |
| P10 — tier revalidation | `c38ea15` | the shared internal tier-update operation under the decision context (a new version of the document that carries the key's tier; seven named refusals before the write, a demotion to EXTRA the promotion validation re-run); the Revise callback's round (tiers now, the first member only, the critic for a tier-only round); the notes in the architect prompt (OR-5 A); B4's seam resolver and the tier-only bible version; 13 new tests, red on the base (11 behavioural, 2 with no entry point there); re-run list 189 green; 5 mutation checks each red |
| P11 — the Revise-round chain | `ec9449d` | the noted-pack round over B4's ONE join (only *k* re-plans; the notes reach their own episode's prompt; ids stable; the invalid dependent reported and blocking Approve until "Revise these too"; order; a failed member and its Retry; a cancelled member); the scoped `story_v3.bible` round (OR-3 A: its own pin, the merge, B3's ladder and critics, the bundle, the join's bible member) and the seam; 16 new tests, red on the bases (the pack cases on the P9 export, the scoped ones on the P10 export); re-run list green in split batches; 3 mutation checks each red |
| P12 — the Tab 3 read model | `d3134df` | one typed model outside `S/contracts/` behind ONE owner-scoped read route (54 routes, 23 V3 — the listed pins), over plain reads: the full and the partial rendering, `version_status`, the round named through its cause chain with its blast radius, the derived seam status (PB-12), the handler's own binding units, the Approve-blocker preview, `invalid_dependents` and `impact_preview`; the golden shape (every field of every model, walked over every payload); 10 new tests, all red on the base (the route answers 404 there); re-run list green (34 + 27; the decisions file 31); 7 mutation checks each red |
| P13 — B-T7..B-T10 end to end + the V1-unchanged sweep | `c2e81e7` (+ test-only `262f854`, `a7afe36`, `757dbef`, `430eb16`, `644c96f`) | test-only: the whole unscripted path through the staging app's own calls with all 24 episodes to `PLANNED` and an open STORY LOCK activation (every call kind answered by its own mock; all 24 packs renderable — B-T7 a — with the prop half proved through the validated boundary by a scripted held prop); Approve by the staging route → N rows + `STORY_LOCKED`, the w03 cadence leaving exactly N rows beside a V1 positive control; Reject → reopen → Revise → Approve by the routes with every prior decision preserved; a worker rebuilt after every cycle mid-repair reaching finalization; the reconciler twins for B5's two call kinds; the production app's tier-only Revise over a registry the production build itself seeds; the five clause maps (every clause → an existing test; B-T6 f and g marked B4's) and the OB-3 oracle check over B5's eleven modules; P11's two recorded gaps closed (`test_death_mid_chain_resumes_the_round`; the Revise-decision and scoped-bible-round conformance chains); 14 + 3 tests; non-vacuity: 2 red on the P11 export, the knob (3 values) and 4 source mutations all red on their own oracles; re-run: the sweep below. **`262f854`** (test-only): the reconciler twins assert that a B5 call the scheduler recovers carries the gateway's provenance (`FAKE_SYNTHETIC`) — B3's check, item 1, on B5's own calls; its mutation red; `a7afe36` stale words in two B4 files; **the sweep — 51 batches, 5,866 unique tests passed, 0 red at each test's last run**; its three reds were three test pins/fixtures (B4's B-T5 guard naming the one reader importer — `757dbef`; B5's own order-dependent pair in the tier file — `430eb16`; A3's `enqueue` surface pin — `644c96f`), each fixed and re-run green, none a production defect |

## Step 0 — the rulings OR-1..OR-5 (all RULED; `DECISIONS.md` "25 Nov 21:00Z — B5 brief accepted; B5 open rulings OR-1..OR-5 ruled",
lines 763–778; full text in `B5-design-note.md` "Opus rulings on OR-1..OR-5", lines 961–982)

| Item | Status | What B5 builds |
|---|---|---|
| OR-1 — the CD7 continuation's fence | **RULED → A** | `JobService.enqueue` gains one additive, default-off keyword admitting `expected == current + 1` only with the live lock-APPROVE decision context of that same scope (an object A1's decision transaction hands the callback). The CD7 job is keyed and fenced at the post-bump revision. The one authorized edit to A1/A3 seam code (`S/core/jobs.py` enqueue + the context hand-off in `S/core/v3_gates.py`'s callback step); A1's and A3's suites stay green unedited. P9 builds it |
| OR-2 — where the round facts persist | **RULED → A** | in the job rows of the same completion transaction; no contract change |
| OR-3 — the scoped bible round's prompt | **RULED → A** | a new B5-owned registered prompt `story_v3.bible_revision` v1 (`owner_package='B5'`), the same model role as `story_v3.bible` v1; B3's v1 row untouched. P2 and P11 build it |
| OR-4 — "a round that would exceed 6 stops" | **RULED → A**, the critique's ceiling reading | the persisted range `e..min(e+5, N)` is a ceiling; the ONE join decides under the scope lock through closure revalidation |
| OR-5 — later `plan_episode` rounds carry no note | **RULED → A** when B4's as-built architect render has a previous-findings block, else **B without stopping** | decided at P11 by reading `prompts_b4.py::render_architect_prompt` (B4's hand-off names its previous-findings block at `:487` — expected A) |

No fallback of the brief is in force: every "while open" clause (P9's stop, P2's and P11's scoped-bible stop) is lifted.

## Migration tail re-audit (Step 0)

At base: `git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -4` → `0080_v3_story_documents.sql`,
`0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql` — B1's four, nothing after, so
**0084 was free** (OB-5). After P1 the tail is **0080–0084, one added** (`0084_v3_lock_approval_provenance.sql`); no applied migration
byte is touched (`git diff --stat 73cd50e -- microdrama/migrations/008[0-3]*` is empty).
At the P13 commit `c2e81e7` the tail is re-read: `microdrama/migrations/0080_v3_story_documents.sql microdrama/migrations/0081_v3_generation_rounds.sql microdrama/migrations/0082_v3_llm_prompts.sql microdrama/migrations/0083_v3_episode_story_bindings.sql microdrama/migrations/0084_v3_lock_approval_provenance.sql` — **0080–0084, one added**;
`git diff --stat 73cd50e c2e81e7 -- microdrama/migrations` names only the new `0084` file (+36 lines).

## Contracts line

At base and after P1 (`p1-contracts.log`): **`contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK` — unchanged.**

The same line at every package's gate and at the P13 commit (`p13b-contracts.log`): **146 / 118 / 190 — unchanged**.
`microdrama/contracts/` (the generated schemas) is byte-identical to the base (`git diff --stat 73cd50e c2e81e7 -- microdrama/contracts`
is empty); B5's contract edits are additive optional fields on STEP INPUTS in `S/contracts/v3_story.py`.

## Anchor drift (Step 0 sweep at `73cd50e`)

A scripted symbol sweep (`/tmp/claude-0/b5-work/anchors.py`, output `anchors.out`) over every symbol the brief's surface table names:
**218 checks — 132 exact, 83 moved or new, 3 false misses** (`v3_job_types :146` and `admission :725` are parameters, not `def`s;
`production.py`'s `build_b2_decision_service :530` is an import — its call is `:531`). Everything that moved was moved by B4 (its P0.5
import in `lock_gate.py`, its three pins in `bible.py`, its lane and mock entries, its step-input pins and round carrier in
`v3_story.py`) or is a B4 symbol the brief named without a line. Each was re-read at its current line before use; none changed a brief
instruction. **The brief is not edited** (it is the orchestrator's); the note's anchors that moved are fixed in the note — "Design-note
edits", rows N-A1..N-A6.

| File | Symbol: brief line → line at `73cd50e` |
|---|---|
| `S/workers/runtime.py` | `def v3_job_types` 146→None; `def _finish` 426→515 |
| `S/llm/step.py` | `_REFUSAL_TO_DEFER` 70→71 (+1); `class LlmCallFailed` 97→100; `class LlmDone` 106→109; `class FrozenLlmCall` 118→121; `invocation_id` 144→112 (+80); `request_text` 148→151 (+5); `class LlmStep` 708→711; `def admission` 725→None; `def ensure` 785→794; `def _begin_under_lease` 891→916; `def _submit` 1030→1057; `def _terminal_replay` 1244→1271 |
| `S/contracts/v3_story.py` | `class CharacterProfile` 462→434 (+1); `class SeasonCriticStepInput` 1053→1104; `STORY_V3_JOB_TYPES` 1073→1124 (+2); `def story_v3_logical_work_id` 1082→1133; `def story_v3_semantic_key` 1110→1161 |
| `S/story_v3/lock_gate.py` | `class SeasonConceptLockHandler` 44→45; `def binding` 58→59; `def conditions` 91→92; `def on_decision` 100→101; `def _approve` 125→126; `def _revise` 223→224; `def _prompt_ref` 286→287; `def build_b2_gate_registry` 301→302; `def build_b2_decision_service` 311→344 |
| `S/story_v3/bible.py` | `MAX_CONTENT_ATTEMPTS` 114→119 (+3); `def approved_proposal` 161→166; `def require_lock_approval` 190→195; `def load_bible_job_inputs` 210→215; `def _pinned_text` 239→244; `def resolve_bible_prompts` 259→264; `def named_error` 297→302; `def history_lines` 495→500; `def _judged` 507→512; `def build_bible_handler` 555→560; `def resealed` 654→659; `def _enqueue_episode_one` 662→667; `def complete_bible` 707→717; `def enqueue_bible_replacement` 839→849; `def bind_bible_replacement` 910→920 |
| `S/story_v3/prompts_b3.py` | `BIBLE_PROMPT_TEXT` 379→345 (+5) |
| `S/pipeline/handlers.py` | `def build_story_gateway` 101→226; `def build_handlers` 135→280 |
| `S/pipeline/mocks.py` | `def _prompt_text` 208→231; `def mock_bible_output` 364→405; `def mock_bible_critic_output` 463→505; `def mock_promoted_profile_output` 470→512; `_DISPATCH` 490→845 (+1); `def mock_story_output` 497→855 |
| `S/pipeline/world.py` | `def runtime` 224→202 (+1); `def _build_llm_reconciler` 393→401 |
| `S/api/compose.py` | `class Services` 72→55; `def build_routers` 236→243 |
| `S/pipeline/production.py` | `def build_b2_decision_service` 530→None; `def build_production_world` None→446 |
| `S/review/v3_ui.py` | `def progress` 277→270 |
| `S/config.py` | `def from_env` 135→139 |
| `S/story_v3/plan_episode.py` | `def complete_episode` None→551; `def enqueue_plan_replacement` None→704; `def bind_plan_replacement` None→784; `MAX_CONTENT_ATTEMPTS` None→124 (+3) |
| `S/story_v3/episode_join.py` | `def _enqueue_season_critic` 322→396; `def next_critic_round` 252→326; `def next_plan_round` 238→312; `def decide_continuation` 180→254; `def read_member_ledger` 142→203; `def round_members` 214→288; `def fail_closed_reason` 222→296; `def _enqueue_member` 267→341 |
| `S/story_v3/episode_assembly.py` | `def derive_continuity` 870→898; `def continuity_fields` 1003→1031; `def chain_continuity` 1012→1040; `def continuity_record` 1023→1051; `def load_plan_job_inputs` 1164→1192; `def resolve_plan_prompts` 1078→1106; `def build_cast_index` None→154; `def assemble_episode` None→843 |
| `S/story_v3/episode_critic.py` | `def critique_episode` 862→864; `def report_findings` 898→900; `RULE_ORDER` 97→56 (+3); `def llm_episode_findings` 930→932 |
| `S/story_v3/prompts_b4.py` | `B4_PROMPT_IDS` 1041→60 (+1); `def register_b4_prompts` 1054→1059 |

Brief-time fact re-verified: **B4 wired the production composition** (`production.py`: `register_b4_prompts(db) :566` beside
`register_b3_prompts(db) :562`), so L23's conditional ("if B4 did not wire production, B5 adds it") does not fire.

B4's own hand-off anchors (read at `8ebf1c8`) moved again in its fix round — the lines at `73cd50e`:
`episode_join.py` `read_member_ledger :203` (was 142), `decide_continuation :254` (180), `round_members :288` (214),
`fail_closed_reason :296` (222), `next_plan_round :312` (238), `next_critic_round :326` (252), `_enqueue_member :341` (267),
`_enqueue_season_critic :396` (322); `plan_episode.py` `MAX_CONTENT_ATTEMPTS :124` (128), `complete_episode :551` (422),
`enqueue_plan_replacement :704` (556), `bind_plan_replacement :784` (636); `episode_assembly.py` `derive_continuity :898` (870),
`continuity_fields :1031`, `chain_continuity :1040`, `continuity_record :1051`, `resolve_plan_prompts :1106` (1078),
`load_plan_job_inputs :1192` (1164); `episode_critic.py` `RULE_ORDER :56` (97), `critique_episode :864` (862), `report_findings :900`,
`llm_episode_findings :932`; `prompts_b4.py` `B4_PROMPT_IDS :60` (1041 — it moved to the top of the module),
`register_b4_prompts :1059` (1054); `render_architect_prompt :487` is exact.

## P1 — migration 0084 (B-6): the lock-approval provenance table

**The DDL as built** (`M/0084_v3_lock_approval_provenance.sql`) — the note's §2.1 DDL verbatim, in 0083's as-shipped shape: the header
comment naming the package and the purpose; `CREATE TABLE v3_lock_approval_provenance (id uuid PRIMARY KEY, schema_version text NOT NULL
DEFAULT '1.0', activation_id uuid NOT NULL UNIQUE REFERENCES gate_activations(id), approval_event_id uuid NOT NULL REFERENCES
approval_events(id), record_id uuid NOT NULL, version integer NOT NULL CHECK (version >= 1), content_sha256 text NOT NULL CHECK (~
'^[0-9a-f]{64}$'), binding_sha256 text NOT NULL CHECK (~ '^[0-9a-f]{64}$'), created_at timestamptz NOT NULL DEFAULT now())`; the trigger
`v3_lock_approval_provenance_append_only BEFORE UPDATE OR DELETE … md_forbid_mutation()`; the 0026/0031-style DO loop adding the statement
TRUNCATE refusal (`v3_lock_approval_provenance_no_truncate`) and `md_forbid_non_integer_numbers` on INSERT OR UPDATE
(`v3_lock_approval_provenance_integer_numbers`). No FK on `(record_id, version)` — the document is addressed through B1's store.

**Guards proved** (`test_b5_lock_approval_provenance_ddl_guards`, direct SQL): the positive insert; **the catalog facts** — `version`'s
`data_type` is `integer`, and each trigger's name, `tgenabled` ('O') and `tgtype` bits (ROW 1 | BEFORE 2 | INSERT 4 | UPDATE 16 for the
integer guard; ROW | BEFORE | UPDATE | DELETE 16 for the append-only; BEFORE | TRUNCATE 32, statement-level, for the TRUNCATE refusal),
and exactly those three triggers; `version = 0` refused (CheckViolation); `content_sha256 = 'zz'` and `binding_sha256` in upper-case hex
refused; a missing `gate_activations` parent and a missing `approval_events` parent each refused (ForeignKeyViolation); a second row for
one `activation_id` refused (UniqueViolation); UPDATE, DELETE and TRUNCATE each refused, the row count still 1 afterwards.
**No fractional-`version` case**, by the brief: a fractional numeric SQL value is coerced to `integer` before the row trigger sees it;
the column type is the guarantee and the catalog check proves the type and the enabled trigger.

**The populated upgrade** (`test_b5_populated_v1_v2_upgrade_through_0084`): the V1+V2 rows seeded as B1's case seeds them, the database
migrated THROUGH `0083`, every pre-existing table's rows and the `schema_migrations` checksums snapshotted (B1's four tables among them;
the new table absent), then `migrate(dsn) == ["0084"]` — **only 0084 applies**; every pre-existing row byte-identical (no row deleted or
rewritten); the 0001–0083 checksums unchanged; every stored V2 document re-validates under schema 2.0 with a byte-identical recomputed
hash; the V1 scope still hashes to its stored value; the new table present and empty; every migration `APPLIED`.
`tests/integration/persistence/test_schema_catalog.py` covers the new table with **no edit** (it discovers the public tables from the
catalog): delete, TRUNCATE and non-integer-number guards, and no disabled guard trigger.

**Every persistence-test site edited (eighteen, each strictly additive):** `X/integration/persistence/test_migrations.py` — the nine
applied-version lists, the three head asserts, the two checksum filters, B1's populated-upgrade head assert and `EXPECTED_TABLES`
(`# B5 (0084)`); `test_season_owner_migration.py` (one list); `test_t045_finality_migration.py` (two lists).
**One more shared row the brief did not list:** `X/integration/v3/test_b_t5_planning_role.py::test_the_role_is_a_plain_login_that_no_migration_creates`
pinned the migration tail as B1's four (`migrations[-4:]`); it now pins `migrations[-5:]` = B1's four **plus** `0084` — never a weaker
pin. Its sibling `test_the_revoked_set_is_exactly_the_seven_tables` needs no edit (the fixture grants `ON ALL TABLES IN SCHEMA public`,
so the new table holds the ordinary grants and the revoked set is still exactly the seven).

**Red** — the FINAL test files on a pristine `git archive` export of `73cd50e` (`microdrama` proven to load from the export;
`red-p1-final.log`): **6 failed, 1 error, every one an assertion or the product's own refusal — none an import error.**
(An earlier red over the whole changed set, `red-p1.log`: 20 failed, 13 passed, 4 errors — the same causes.)

| node id | red line on `73cd50e` |
|---|---|
| `test_migrations.py::test_b5_populated_v1_v2_upgrade_through_0084` | `AssertionError: assert [] == ['0084']` — `Right contains one more item: '0084'` |
| `test_migrations.py::test_b5_lock_approval_provenance_ddl_guards` | `assert None == ('integer',)` — the column does not exist on the base |
| `test_migrations.py::test_b1_populated_v1_v2_upgrade_through_b1` | the applied list lacks `0084` (`Right contains one more item: '0084'`) |
| `test_migrations.py::test_fresh_create_has_every_entity_group` | `EXPECTED_TABLES <= _tables(dsn)` — `'v3_lock_approval_provenance'` missing |
| `test_season_owner_migration.py::test_the_relation_is_append_only` | ERROR in its fixture's own applied-head assert (the same mismatch) |
| `test_t045_finality_migration.py::test_migration_0025_upgrades_and_reads_back` | the applied list lacks `0084` |
| `test_b_t5_planning_role.py::test_the_role_is_a_plain_login_that_no_migration_creates` | `At index 0 diff: '0070_v3_cards_duplicate_flag.sql' != '0080_v3_story_documents.sql'` — the tail the test reads is four files on the base |

WIP: `wip/b5-p1-red` (`d8d3c88`, parent `73cd50e`) — the final P1 test files.

**Green (the worktree):** `p1-green-d` — the two new cases, 2 passed. **The re-run list — the whole `tests/integration/persistence`
directory: `p1-persistence` — 169 passed (163 s)**; with B4's two planning-role cases beside it: `p1-green-b`/`p1-green-c` runs (41
passed, the DDL case red on its own authoring — below). `make lint` — "All checks passed!" / "785 files already formatted";
`make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".

**Three test-authoring faults, caught before the commit and fixed in the test** (the migration never changed): `pg_trigger.tgtype`'s ROW
bit was left out of three expected values (the real append-only value is 27, not 26); the "missing `approval_event_id`" case reused the
already-inserted `activation_id`, so PostgreSQL's UNIQUE index entry answered before its FK triggers (the case now names a second
activation row); and bit constants named `insert`/`update` shadowed the test's own SQL variable.


## P2 — the prompts, the pin, the mocks, the dispatch and the registration

**As built.** `S/story_v3/prompts_b5.py` (new) holds B5's TWO prompts — OR-3 A makes the second one ruled in, so the brief's "while
OR-3 is open" stop does not apply:
- **`story_v3.season_critic`, version 1**, `owner_package='B5'`, call marker `[call: story_v3.season_critic]`, Opus. A
  deterministic single-pass render over `> ` value lines (B3's render rule, imported): per episode its own `episode N:` section
  (titles, synopsis, the scenes' story day / local time / location / cast, the psychology entries, the reveals, the debts the pack's
  typed `PAYOFF_SETTLEMENT` effects settle, the promise / payoff / escalation prose and the cliffhanger beat's text), beside the season
  plan (B4's `season_plan_text`), the cast with psychology by story state and drift exclusions (B4's `cast_text`), the extras roles'
  keys, the ledger (a debt's STORED status label is not rendered), the seam (B4's `_seam_text` — no status label) and the previous
  attempt's findings. **Never a version, a hash or a record id** (proved). **The finding's target is typed**
  (`{kind: episode|debt|character|section|seam_thread, ref?, episode_number?}`), `evidence` non-empty at the frozen schema.
- **`story_v3.bible_revision`, version 1** (OR-3 A; the same model role as `story_v3.bible` v1), call marker
  `[call: story_v3.bible_revision]`. Its render carries the notes that target the sections or the seam, the CURRENT bodies of exactly
  the noted sections, the CURRENT SEAM block's threads and one trusted line `revise seam: true|false`; it returns only the revised
  parts (`{"sections": [...], "seam": {"threads": [...]}}`) whose two sub-schemas are B3's frozen bible schema's own section item and
  seam (referenced from `prompts_b3._BIBLE_SCHEMA`, never re-declared). The render refuses an empty input block: no note, a note that
  targets nothing, a missing seam, a section no note names or listed twice, nothing to regenerate.
- **The size bound** (a pending-ruling default): per-field clips (title 160, synopsis 600, scene 200, a psychology state 150, promise
  360, a payoff-debt line 240, escalation 360, the beat 360; at most 6 psychology entries, 3 payoff-debt lines, 8 reveals, 6 settled
  debts) keep an episode's outline ≤ 7,000 characters and the whole prompt ≤ 250,000; a clip appends ` …`; the render refuses to
  exceed either. Proved by construction: thirty episodes whose every text field is at the contract's maximum render under the bound.
- **`register_b5_prompts(db)`** — one short own transaction, idempotent, `Conflict` on a different registered row — runs at **all three
  compositions** beside `register_b4_prompts(db)`: `S/pipeline/world.py`, `S/api/compose.py` (under the `_NullDb` guard) and
  `S/pipeline/production.py`. The pin resolvers `season_critic_prompt_ref(tx)` / `bible_revision_prompt_ref(tx)` answer `NotFound` on
  an unregistered composition.
- **The pin:** `SeasonCriticStepInput.prompt_ref` (optional, so pre-B5 payloads stay valid; step inputs are not generated schemas —
  `make contracts-check` unchanged) is stamped at B4's terminal continuation (`episode_join.py::_enqueue_season_critic`) from the
  registry. **B4's two absence pins flipped to presence pins** (the listed rows), each read from the PERSISTED job input.
- **The mocks** (`S/pipeline/mocks.py`, B5's own block; `_DISPATCH` gains the two entries): `mock_season_critic_output` →
  `{"findings": []}`; `mock_bible_revision_output` → for each `section_path` the request lists, a body derived from that path, and the
  seam's threads UNCHANGED field by field (each `seam thread N:` section's LAST value line is the template's `reserves growth:` flag
  line — a section without it is refused, never guessed). Both read template-owned structure only: a trusted template line, and the
  value lines of a label the render fills with identifiers. B2's, B3's and B4's kinds behave exactly as before (each mock over its own
  request).

**Red** — the FINAL test files on a pristine `git archive` export of `09a301e` (P1; `microdrama` proven to load from the export;
`red-p2-final.log`): **29 failed — 7 behavioural, 22 by the missing module** (the base has no `prompts_b5` entry point:
`ModuleNotFoundError: No module named 'microdrama.story_v3.prompts_b5'` ×21 and `ImportError: cannot import name 'prompts_b5'` ×1 — the
render, registration, composition and revision-mock cases).

| node id | red line on `09a301e` |
|---|---|
| `test_story_v3_plan_episode.py::test_the_whole_initial_chain_ends_in_exactly_one_season_critic_job` | `assert None == 'story_v3.season_critic'` — the persisted critic job carries no pin (B4's flipped row) |
| `test_v3_episode_join.py::test_the_whole_initial_chain_ends_in_exactly_one_season_critic_at_round_one` | the same line (B4's flipped row) |
| `test_v3_season_critic_prompts.py::test_b4s_terminal_continuation_carries_the_pin` | `assert None == 'story_v3.season_critic'` |
| `…::test_a_step_input_without_a_pin_still_validates` | `assert 'prompt_ref' in {… SeasonCriticStepInput.model_fields …}` — the base has no such field |
| `…::test_every_call_site_of_b4s_registration_registers_b5s_too` | `assert 'register_b5_prompts(db)' in …api/compose.py…` |
| `…::test_the_lane_output_dispatch_answers_each_call_kind` | a PROPOSAL output answered the season-critic call: `{'proposals': …} == {'findings': []}` |
| `…::test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading` | the same (the lane fell through to the proposal mock) |

WIP: `wip/b5-p2-red` (`1e6c920`, parent `09a301e`).

**Green (the worktree).** The new file `X/integration/v3/test_v3_season_critic_prompts.py` — **27 passed** (`p2-green-c`): registration
idempotent / owned by B5 / immutable; every call site of B4's registration registers B5's too; each of the three compositions
registers both prompts on a fresh database; the critic render's OB-3 byte-for-byte oracle (pure; the repair render is a new frozen
text); every episode's outline and never a version / hash / record id; the bound by construction (30 max-length episodes); the
delimited framing (a marker, a call marker, a label, a trusted line and an instruction in a pack, a bible section, a drift exclusion,
a seam thread, the ledger and a finding — verbatim on `> ` lines, template lines identical to an honest twin's); one-pass substitution;
the empty-block refusals; the critic mock against its frozen schema (and the typed target's refusals); the lane dispatch per call kind
(all eight markers) and the forged marker; the pin on B4's continuation; a step input without a pin; and for the revision prompt its
oracle over three shapes, exactly the noted sections and the notes, its refusals, its framing, one-pass substitution, its mock against
its frozen schema with the seam echoed field by field, and the forged note. **The re-run list** (alphabetical, two batches):
`p2-rerun-a` — `test_production_composition.py`, `test_story_v3_plan_episode.py` (B4's flipped pin): **82 passed**; `p2-rerun-b` —
`test_v3_bible_prompts.py`, `test_v3_episode_join.py` (B4's flipped pin), `test_v3_episode_prompts.py`, `test_v3_llm_prompts.py`,
`X/unit/pipeline/test_pipeline_world.py` (T029): **93 passed**. `make lint` — "All checks passed!" / "788 files already formatted";
`make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".

**Found in the build, fixed before the commit.** Two defects in the revision mock, both caught by the test that asserts the reading's
EFFECT over the real record (`::test_the_revision_mock_satisfies_its_frozen_schema_and_echoes_the_seam`): a thread's `description`
was returned as a list of lines, and one label was used directly as a dict key — and the flag line B4's `_seam_text` writes under no
label was being read as a constraint. The first green run also showed the lane tests red for the right reason (a proposal output
answering the critic call) before the dispatch entries existed.


## P3 — the deterministic season rules and closure revalidation (pure)

**As built.** `S/story_v3/season_rules.py` (new), pure over a scope's records — no database, no clock, no stored
label a typed effect derives:
- **`critique_season(*, bible, packs, seam, episode_count, effective_tiers=None)`** — phase-B §6.2. The episode
  count against the LOCK authority (`season_episode_missing`, `season_episode_out_of_range`,
  `season_lock_authority_mismatch`); debts and the seam through typed effects only
  (`season_debt_reference_unknown` — a `PAYOFF_SETTLEMENT` effect or a seam thread's open payoff naming an
  unknown `debt_id`; `season_ledger_invalid` — B1's own `validate_v3_season_story_ledger` refusing;
  `season_debt_unpaid`; `season_seam_status_label_mismatch`; `season_seam_thread_resolved` — derived);
  **the impossible wardrobe day, both halves as one tracked rule** (`season_wardrobe_change_without_effect`
  inside a scene, `season_wardrobe_day_contradiction` across a scene break or the episode boundary, against
  the wardrobe history); **an escalation step that regresses** (`season_escalation_regressed`, MAJOR); and
  **the §6.1 re-check through B4's own `critique_episode`** over the continuity chain folded from the packs
  given. Fixed order; an empty list is the passing case.
- **`revalidate_forward(*, bible, packs, earliest, effective_tiers=None)`** — phase-B §5.5: from the earliest
  regenerated episode, the continuity-dependent §6.1 rules of each stored later pack against the NEW chain;
  a failing pack is one CRITICAL `continuity-dependent` naming the episode.
- **The repair membership (OR-4 A):** `authorized_range(e, N)` = `e..min(e+5, N)` (the ceiling);
  `next_repair_member(...)` → `member` / `critic` (a survivor or the finale) / `over_cap` (the preview);
  `over_cap_finding` + the pinned grammar `impact preview: episodes 7, 8 would re-plan; …` and its reader
  `impact_preview_episodes`; `season_report_findings` maps every kind of finding into the persisted report's
  shape.
- **The listed row on B4's file:** `episode_critic.py` — `critique_episode` and its psychology rule gain the
  defaulted parameter `effective_tiers` (character key → tier over the EFFECTIVE profiles), so a newly
  promoted extras role is held to the psychology rule; absent, B4's behaviour is unchanged (its own tests
  green). In the season report that catch is CRITICAL `season_promoted_psychology_missing` (PB-13); a bible
  character's own missing entry stays B4's MAJOR.

**Seven readings the spec left to the build** are pinned in the note (`[b5-6]`…`[b5-12]`) and listed under
"Pending-ruling items": the escalation rule's mechanical form; the seam thread's derived status; the wardrobe
rule as one tracked rule; **the recap's `recap_source` pin read apart in the season re-check** (after a re-plan
a stored later pack names a superseded predecessor by construction — the recap's CONTENT rules decide, or no
later pack could ever "survive" as the note's §4 requires); PB-13's catch at CRITICAL; the closure rules'
membership; the ceiling's arithmetic; and B4's rule 1's blindness on a stale-hash constructed record.

**Red** — the FINAL test file on a pristine `git archive` export of `93c2ca0` (P2; `microdrama` proven to load
from the export; `red-p3-final.log`): **the base has NO ENTRY POINT** — every case calls the module this
package adds: `ImportError: cannot import name 'season_rules' from 'microdrama.story_v3'` at collection
(`test_v3_season_rules.py`, 1 error). No behavioural red is possible for a new module; none is claimed.

**Green (the worktree).** `X/integration/v3/test_v3_season_rules.py` — **37 passed** (`p3-green-f`), every
defect a scenario-built record (a pack re-sealed through B1's model, or re-assembled from the lane's wire over
the real previous state and predecessor through B4's assembly; a twin built the same way with no mutation is
a clean season still):
- **a clean season** — nothing, and pure;
- **a premature secret** (CRITICAL through the re-check; its control legal from the planned episode);
- **the impossible wardrobe day, both halves** — two outfits inside one scene with no effect, and its
  control with the effect (and an effect naming ANOTHER outfit authorizing nothing); across a scene break on
  one story day against the wardrobe history, and its control; on the day the previous episode ended, and its
  control on a later day;
- **a seam thread RESOLVED in the finale through typed-effect derivation** (a `PAYOFF_SETTLEMENT` resolving
  its last debt), its control with a debt still open; **the label ignored both ways** (four cases);
- **an unpaid debt at the finale** unless a seam thread holds it; **a `PAYOFF_SETTLEMENT` (or a seam thread)
  naming an unknown `debt_id`**; the ledger against the LOCK authority through B1's own validator;
- **the episode count against the LOCK authority** (a missing pack — and nothing else; out of range; another
  authority; a count outside the band refused);
- **an escalation step regressing** (A, B, A) with two controls;
- **the §6.1 re-check with the effective tiers** — a newly promoted speaker with no psychology entry is
  caught ONLY under them, as CRITICAL; a bible character's stays B4's MAJOR and is never lifted;
- **the four model-refused defects** (>2 speakers in a beat, >5 in an episode, a 4th distinct location, an
  out-of-enum emotion): each fires in the pure critic on a **correctly sealed `model_construct`ed** record
  (the store's own check passes on it — the shared store is no oracle and is not touched), AND each one's raw
  candidate output is refused **by name at B4's validated planning boundary with no pack row** — all four at
  the assembly, two of them also through the REAL handler (three scripted attempts → `FAILED`,
  `EPISODE_INVALID`, the LAST attempt's named error, nothing persisted, `BLOCKED (failed)` projected);
- **a recap entry naming a beat absent from episode n−1** (OB-17) in the re-check;
- **deterministic order**, the same list twice;
- **`revalidate_forward`** flags exactly the later pack that fails the new continuity and no other; a
  survivor twin flags nothing; the regenerated episode itself is never judged;
- **the repair membership**: the ceiling of six; the stop at a survivor (though later episodes lie inside the
  range), the finale and the cap; the seventh member = the impact preview in the pinned grammar (and what is
  not one);
- **the season report**: every kind of finding in order, `llm-` prefixed, evidence bounded, a valid
  `CriticReportV3`.

**The re-run list** (the one shared file touched is B4's critic): `test_v3_episode_critic.py`,
`test_v3_episode_critic_switch.py` — **80 passed** (`p3-rerun`).

**Mutation checks (L27)** — each guard reverted ALONE on a copy of the package (`/tmp/claude-0/b5-work/mut.sh`:
the anchor asserted to occur exactly once), the named test run against the copy; the worktree is never touched:

| # | Guard reverted (`season_rules.py`) | Its test went red |
|---|---|---|
| 1 | a change needs an authorizing effect (`if outfit not in authorized…` → `if True`) | `…inside_a_scene…` and `…across_a_scene_break…` — the two with-the-effect controls: 2 failed, 2 passed |
| 2 | the seam status read from the stored label | `test_the_seam_status_label_is_ignored_both_ways` — 2 failed, 2 passed |
| 3 | the ceiling off by one (`e+6`) | `test_the_repair_range_is_a_ceiling_of_six…` — 1 failed |
| 4 | the `recap_source` pin counted in the re-check | `test_revalidate_forward_flags_exactly…` (the survivor's verdict) — 1 failed |
| 5 | PB-13's catch not lifted (B4's MAJOR kept) | `test_a_newly_promoted_speaker…` — 1 failed |
| 6 | the story-day rule dropped (any change flagged) | `…on_the_day_the_previous_episode_ended…` — 2 failed |
| 7 | a seam-held debt reported unpaid | `test_an_unpaid_debt_at_the_finale…` (the held control) — 1 failed |
| 8 | the finale rule reading no effects | `test_a_seam_thread_resolved_in_the_finale…` — 1 failed, 1 passed |
| 9 | closure revalidation judging the regenerated episode | `test_revalidate_forward_flags_exactly…` — 1 failed |

WIP: `wip/b5-p3-red` (`96b180d`, parent `93c2ca0`). `make lint` — "All checks passed!" / "790 files already
formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
The untouched set is byte-identical to P2 (`prompts_b2/b3/b4.py`, `demands.py`, `store.py`, `episode_assembly.py`,
`plan_episode.py`, `S/llm/`, `S/core/`, `S/workers/`, `M/`).

**Found in the build (fixed before the commit).** The ceiling's arithmetic held seven episodes, not six (the
smoke test); the episode-count guard admitted 19 (the band's floor was not applied). **Found and recorded, not
fixed** — "Findings" 3, 4 and 5: the handler's architect-side checks pass the speaker-cap and emotion defects
(B1's pack rules run only once the translation is applied, so the refusal follows the translation call); B4's
rule 1 is blind to after-validator errors on a stale-hash constructed record; a surviving later pack's stored
continuity state is the one derived at its own completion.


## P4 — the demand list (pure)

**As built.** `S/story_v3/demand_list.py` (new), pure:
- **`key_index_from_wires(*, scope, bible_wire, pack_wires)`** — where a pack-minted id's key comes from. A pack and a
  continuity state carry demand IDS, never keys; an outfit, an appearance state or a prop first named by a pack was minted
  from a key that lives only in the model's STORED output (the bible generation's seed, a plan attempt's architect output).
  The index is `id -> ItemKey(kind, logical key)`; `SAME` and `@k` mint nothing. On the real season: eight ids.
- **`derive_demand_list(*, scope, bible, packs, tiers, keys)`** — one `LogicalDemandV3` per item a scene uses, every id
  through the one minter, a fixed order (by kind, then by key). `tiers` is B3's `effective_tier_table` (the effective
  profiles). **The promotion merge:** a promoted role's demand is the `CHARACTER` demand (the minter's CHARACTER id, the
  profile's tier, `merged_from_role_key`, the role's own usage); the packs still reference the role's id and resolve to it;
  no second identity demand. One voice demand per speaker (its scenes, its emotions); identity coverage for
  `PRINCIPAL`/`SUPPORTING` or any `RECOGNISABLE` framing; one `LOCATION` demand per `location_key` listing each light state
  with its local times and usage.
- **`check_demand_list(*, packs, demands, aliases)`** — the two-way check as named errors: an unresolved reference; a
  speaker with no voice demand; a (location demand, light state) used and not listed; a listed light state no scene uses;
  an unused demand. The derivation runs it over its own output. A colliding or ambiguous key is named BEFORE B1's model.
- **`demand_counts`** (the screen's counts: by kind, the characters by tier, the total) and **`demand_list_record`**
  (seals `demands:<scope>` through B1's own `seal`).

**The proof-prop flag (C-N2) — a gap in the records, handled fail-safe** ("Findings" 9, "Pending-ruling items" 10): a V3
pack has no typed beat→prop link (B1's field mapping dropped V2's `proof_object_ids`; B4's architect output contract
never asks for it), so "the prop a beat depends on as evidence" cannot be derived. Every prop any scene uses is flagged
`proof_prop` — nothing is droppable — until a typed link exists.

**Red** — the FINAL test files on a pristine `git archive` export of `489b76a` (P3; `microdrama` proven to load from the
export; `red-p4-final.log`): **the base has NO ENTRY POINT** — `ImportError: cannot import name 'demand_list' from
'microdrama.story_v3'` at collection. No behavioural red is possible for a new module; none is claimed.

**Green (the worktree).** `X/integration/v3/test_v3_demand_list.py` — **12 passed** (`p4-green-d`), over the real planned
season with a SECOND, naive walk of the packs written in the test as the completeness oracle:
- **completeness both ways, with exactly each episodes and scenes** — every demand's usage equals the oracle's; the
  season's shape pinned (3 characters, 4 outfits, 4 appearance states, 1 location with 1 light state at `09:30` across 24
  episodes, 1 extras role framed `BACKGROUND`, 3 voices, no prop); no orphan demand (a bible character no scene uses is
  not listed);
- **every id is the minter's**; pure; a fixed order; the record sealed at `demands:<scope>`;
- **ids stable across a re-plan that keeps the item** (B-T8 b, the pure half): a re-plan of one episode that keeps every
  item changes nothing; one that gives the foil a new outfit adds exactly one demand and every kept id is byte-identical;
- **the promotion merge** (B-T8 d): one `CHARACTER` demand with lineage and the role's usage, the minter's CHARACTER id (not
  the role's), the packs' references resolving to it — and to nothing without the alias (the negative control, counted
  independently); no second identity demand; the counts by tier move from `{PRINCIPAL 1, SUPPORTING 2}` to `{PRINCIPAL 1,
  SUPPORTING 3}`;
- **one voice demand per speaker with the emotions its lines use** (and a speaker owed one);
- **identity coverage** for principals, supporting or any recognisable framing (an `EXTRA`-tiered profile needs it only
  when framed recognisable);
- **the proof-prop flag** (the fail-safe default pinned; one demand per `prop_key`, its state a field);
- **OB-4's per-(demand, light state) check** (a night scene listed with its own local time; a stripped pair and a padded
  pair each a named error; a location the bible does not hold refused);
- **an unresolved reference and an unused demand are each a named error**; the derivation refusing — naming the scene — an
  outfit id the stored outputs never minted, and an index entry that does not mint back;
- **a colliding key is a named error before the model's** (a key that is both a character and an extras role; the same key
  twice in one role kind is one person);
- **the key index** reads the stored outputs; a seed's id and a pack's id for one outfit are equal.

**The re-run list:** `test_v3_tiers.py` — **21 passed** (`p4-rerun`).

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all nine red:

| # | Guard reverted (`demand_list.py`) | Its test went red |
|---|---|---|
| 1 | the promotion merge (a promoted role kept as `EXTRAS_ROLE`) | `test_the_promotion_merge_is_one_character_demand…` — 1 failed |
| 2 | the unused-demand rule | `test_an_unresolved_reference_and_an_unused_demand…` — 1 failed |
| 3 | the index entry's mint-back check | the same — 1 failed |
| 4 | the ambiguous-key rule | `test_a_colliding_key_is_a_named_error_before_the_models` — 1 failed |
| 5 | the per-(demand, light state) rule | `test_ob4_the_light_state_check_is_per_demand_and_light_state` — 1 failed |
| 6 | the recognisable-framing clause of identity coverage | `test_identity_coverage_is_required…` — 1 failed |
| 7 | the voice-per-speaker rule | `test_one_voice_demand_per_speaker…` — 1 failed |
| 8 | a voice's emotions | the same — 1 failed |
| 9 | `SAME` minting an outfit in the key index | `test_the_key_index_reads_the_stored_outputs…` — 1 failed |

WIP: `wip/b5-p4-red` (`1e0b55e`, parent `489b76a`). `make lint` — "All checks passed!" / "792 files already formatted";
`make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK". The untouched set is
byte-identical to P3 (`demands.py`, `tiers.py`, `store.py`, the registered prompt modules, `S/llm/`, `S/core/`,
`S/workers/`, `M/`).

**Found in the build (fixed before the commit).** The two-way check did not count a VOICE demand as used by its speaker's
scenes (the probe); the checker now also names a speaker with no voice demand. Test-authoring faults caught by the
first green run: an expected emotion order against the vocabulary's, a concatenated "sorted" list, a count that forgot
the merged demand turning unused, and a speaking beat placed in the scene the role is already visible in.


## P5 — the binding, finalization and the provenance resolver

**As built.** `S/story_v3/finalization.py` (new); the note's pins are `[b5-17]`…`[b5-20]`.
- **`build_binding(*, scope, content_revision, version, bible, packs, continuity, demand_list, seam, tiers,
  promoted, episode_reports, season_report, now)`** — pure, → `(StoryLockBindingV3, binding_sha256)`. The members in the note's §2.1 order, each
  its identity triple (`triple(record)` — the record's own `content_sha256` stays B1's whole-record seal); the packs canonicalized by episode, a list
  that is not `1..N` refused; one continuity triple per pack in episode order, **verified through B1's `verify_binding_continuity`** (PB-9 — a
  mismatch is `FinalizationRefused`, before the record is sealed); the tier table `[character_key, tier]` sorted by key, each key once; the
  profiles by key; the critic reports episodes ascending then the season. **`binding_sha256`** = `canonical_hash(binding_preimage(...))` — a leading
  `planning_scope_id`, then exactly §5.4's member classes; a separate typed value in B5's code, no field added to B1's record. The address is
  `story-lock:<scope>:<content_revision>`; the version is the caller's.
- **`load_finalization_inputs(tx, store, scope)`** — the read phase (own readonly transaction, or the completion's): the current bible and seam;
  the approved proposal **by LOCK hash** with its approval re-proved (B3's `approved_proposal`, `require_lock_approval`, reused); the packs,
  continuity records and episode critic reports `1..N` (N = the approved proposal's `episode_count`); the season report; the EFFECTIVE tier table
  over the promoted profiles; the key index over the stored model outputs ([b5-13]). Anything missing is a named `FinalizationRefused`.
- **`finalize_in(tx, *, tracks, store, inputs, track, now, correlation_id, opened_by_job, fault)`** — on the CALLER'S completion transaction
  (the caller holds `#2a` — `track` is that row — and `#4`, and has finished its own job through the shipped seam): (1) the deterministic season
  rules re-run against the effective profiles and tiers (`season_rules.critique_season`); the LLM findings, the closure findings and the over-cap
  preview carried forward (`CARRIED_RULES`), every other deterministic finding recomputed; a changed list is a NEW version of
  `critic:<scope>:season`, and that report is the bound one (an unchanged verdict writes no version); (2) the demand list (`demand_list.derive_demand_list`,
  sealed as `demands:<scope>`); (3) the binding; (4) `BIBLE → PLANNED` **only when no `story-lock` document exists and the track reads
  `BIBLE`** — otherwise nothing, whatever the track reads; a track reading neither refuses by name; (5) `open_gate(STORY_LOCK, …,
  binding_sha256=the binding's)` after the advance, so the activation carries the post-transition revisions. `fault="before-commit"` raises
  `FaultInjected` as the LAST statement inside the transaction block (the test-only probe). It writes documents, the edge and the activation —
  nothing else.
- **`current_binding(tx, store, scope, *, content_revision, now)`** — the §2.1 hash recomputed from current content: what the STORY LOCK
  handler's `binding()` will answer (P8).
- **The provenance (B5R2-4):** `record_lock_approval(tx, *, activation_id, approval_event_id, binding, binding_sha256)` — the INSERT into
  `v3_lock_approval_provenance` (0084), the table's one writer, for the Approve callback; **`resolve_approved_story_lock(tx, store, *, scope,
  approval_event_id)`** → `ApprovedStoryLock(approval_event_id, activation_id, record, binding_sha256)`: approval event → its activation → the
  row → the EXACT `(record_id, version)` read through B1's store, its `content_sha256` and its recomputed member hash verified against the row's.
  `NotFound` for anything but a STORY LOCK APPROVE of that scope; `Conflict` for a missing row, another event's row, an unresolvable version or
  a differing hash. It never builds the address from the track's current fence.
- **The one `S/core/` edit (OB-7):** `AVAILABLE_PLANNING_EDGES` gains exactly `"BIBLE": "PLANNED"` (and its comment). Nothing else in `S/core/`.

**Red** — the FINAL test files on a pristine `git archive` export of `ea9be40` (P4; `microdrama` proven to load from the export; two runs):
- `red-p5-edge-final` — **behavioural:** `test_commands.py::test_a1v10_no_plain_planning_edge_is_available_in_a1` —
  `AssertionError: assert {'IDEA': 'PRO...KED': 'BIBLE'} == {… 'BIBLE': 'PLANNED'}` (`Right contains 1 more item: {'BIBLE': 'PLANNED'}`); the
  `("STORY_LOCKED", "CASTING")` case passed on the base (the row got narrower, never weaker).
- `red-p5-final` — **the base has NO ENTRY POINT:** `ImportError: cannot import name 'finalization' from 'microdrama.story_v3'` at collection
  (`test_v3_story_lock_binding.py`, 1 error). No behavioural red is possible for a new module; none is claimed.

WIP: `wip/b5-p5-red` (`c55d291`, parent `ea9be40`).

**Green (the worktree).** `X/integration/v3/test_v3_story_lock_binding.py` — **15 tests** (plus the two A1V10 pins = 17 in one batch,
`p5-green-i`). One real planned 24-episode season per module-scoped fixture: `canon` for the pure cases, `ready` for the finalization cases
(run inside a transaction the `fin` fixture ROLLS BACK — one season serves them all); the cases that must show COMMITTED state build their own:
- **the members in the note's §2.1 order** — the preimage's keys, the model's member fields, each member its triple, 24 packs, 24 continuity
  records, the reports then the season; B1's whole-record seal verified (`verify_v3_record_hash`);
- **`binding_sha256` is sensitive to each member and to nothing else** — each member class moved (the bible; a re-planned pack WITH its continuity;
  a continuity version alone; the demand list; a seam version; the tier table; a promoted role with its profile; an episode report; the season
  report), the scope (the leading `planning_scope_id`), and NOT the envelope (version 7, another content revision); the same members derived twice
  hash alike; it equals the canonical hash of the member preimage and is recomputed from the record; the PB-9 probe (a pack version its continuity
  does not name) refuses;
- **PB-9** — a continuity record whose source pin names another pack version refuses by name; a list out of episode order, reversed or short
  refuses; packs not `1..N` (episode 1 missing; episode 1 twice) refuse; a reversed pack list is canonicalized to the same binding and hash;
- **the tier table is the derived projection** — a promoted role reads its profile's tier (`SUPPORTING`, not the bible's `EXTRA`), each key once,
  bound sorted whatever order it arrives in (the same hash), a duplicate key refused by name; the profile's triple is the bound one;
- **the key `story-lock:<scope>:<content_revision>`** and the version advancing under an unchanged address with the same members;
- **finalization, initial (committed)** — `demands` v1 and `story-lock` v1, `BIBLE → PLANNED` exactly once (the scope's four transitions, the last
  one the edge), `revision` +1 and the fence unchanged, ONE STORY LOCK activation open with the post-transition revisions and the binding's hash,
  one `gate.opened` for STORY LOCK, `opened_by_job` the critic job; the bound report is the critic's own;
- **re-finalization** — a Revise (A1's recorder and single revision writer, `revision` only) → a re-plan → binding v2 UNDER THE SAME FENCE,
  `PLANNED` retained, no repeated edge, a FRESH activation over a new hash while the Revise's stays closed; the unchanged demand list keeps v1 and
  is the bound one;
- **L26's matrix (four cases)** — `BIBLE` + no binding: finalizes and takes the edge; `PLANNED`: never advances; a binding present: never
  advances again whatever the track reads; `LOCKED`: refuses by name, writing nothing more;
- **the control for PB-13** — an unchanged verdict binds the critic's own report and writes no new version;
- **finalization persists the post-promotion findings and binds that report (B-T8 e)** — the critic's pass wrote an LLM finding, a closure
  finding, an over-cap preview and a stale deterministic finding; a promotion then landed: the newly promoted speaker's missing psychology
  appears 24 times as CRITICAL `season_promoted_psychology_missing`, the three carried, the stale one dropped, a NEW season-report version (v3)
  written in the finalization transaction and BOUND (not the pre-promotion v2); the profile and its tier bound; the gate opens with its CRITICALs;
- **CRITICAL findings do not stop the gate opening** — an unknown `debt_id` in the final set is persisted and the activation opens;
- **a derivation failure writes nothing and opens nothing** — in the open transaction nothing is written or opened after the report step; and
  its COMMITTED twin: the first step's new season-report version rolls back with the whole completion (the critic's v2 with its stale finding
  stands, 25 v1 documents beside it), no demand list, no binding, no edge, no activation, no event, both revisions unchanged — then the real inputs
  finalize cleanly exactly once;
- **the commit-boundary probe (PB5-2)** — `fault="before-commit"` after every write and the activation: nothing committed (the scope's history
  unchanged: three transitions, one gate event — the SEASON_CONCEPT gate's), and the scope then finalizes exactly once;
- **the resolver (B5R2-4, the same-fence case)** — finalization (v1, activation A) → a Revise closes A (`revision` only) → the round → a
  re-finalization (v2 UNDER THE SAME FENCE, activation B) → an Approve on B written in A1's order (the recorder → the provenance row BEFORE the
  bump → the single revision writer; the fence moves to +1): the resolver answers exactly what was approved — record, version 2, seal, hash,
  activation B — never an address built from the track's CURRENT fence (which names no document); the members recompute to the provenance's hash; a
  REVISE is `NotFound`, an unknown event too, another scope's too; an Approve recorded WITHOUT its provenance row is a named `Conflict`; the
  table holds exactly one row.

**The re-run list:** `test_commands.py`, `test_gate_rules.py`, `test_story_v3_store.py`, `test_v3_tiers.py` — **80 passed** (`p5-rerun`; the two
A1V10 rows updated as listed: `:222-233` gains `"BIBLE": "PLANNED"`, `:235-262` keeps `("STORY_LOCKED", "CASTING")` alone).

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`; the anchor asserted to occur exactly once), all five red:

| # | Guard reverted (`finalization.py`) | Its test went red |
|---|---|---|
| 1 | the initial-finalization predicate (`not had_binding and state == BIBLE` → `state == BIBLE`) | `test_the_advance_matrix` — 1 failed |
| 2 | PB-9's verification (a mismatch returns a sealed binding with a dummy hash) | `test_the_continuity_verification_refuses_a_mismatch` — 1 failed |
| 3 | the resolver reading the track's current fence for the address | `test_the_resolver_answers_the_exact_approved_binding_across_same_fence_versions` — 1 failed |
| 4 | the carry-forward of the closure findings and the over-cap preview | `test_finalization_persists_the_post_promotion_findings_and_binds_that_report` — 1 failed |
| 5 | the re-validation run without the effective tiers | the same — 1 failed |

`make lint` — "All checks passed!" / "794 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190
invalid examples; OK" (no contract touched). Untouched and byte-identical to P4: `S/core/jobs.py`, `S/workers/runtime.py`, `S/core/v3_gates.py`,
`S/core/v3_approvals.py`, `S/llm/`, `S/contracts/`, `S/story_v3/store.py`, `demands.py`, the registered prompt modules, `M/`.

**Found in the build (fixed before the commit).** No implementation defect surfaced. The test file was authored in session 1 and first RUN in
session 2: its first green run failed 11 cases, every one a test-authoring fault — the module alias `fin` shadowed the fixture of that name
(pytest resolved no fixture); the model's `continuity` member is a list; the test's own preimage took the tier table unsorted; a reversed pack list
expects a refusal where the builder canonicalizes (replaced by a genuinely short list and a duplicated episode, with the reversed list kept as
the canonical-order control); the scope's event history (IDEA→PROPOSED→LOCKED→BIBLE and the SEASON_CONCEPT gate's own event) counted as if it
were STORY LOCK's; `domain_events` has no `id` column (ordered by `global_position`); a re-seal of identical fields is the same record (the
seam, continuity and report probes now bump the version); the lead was already `PRINCIPAL` (the tier probe demotes it); a re-planned pack without
its continuity state — PB-9 refused correctly, the probe now moves both. The fixture binding follows the lint convention of P3/P4
(`canon = support.canon`), and the autouse OB-3 oracle now also covers the `ready` season's database.

## P6 — the `story_v3.season_critic` handler

**As built.** `S/story_v3/season_critic.py` (new); the note's pin is `[b5-21]`.
- **The frozen call:** `critic_call_id` = `story-v3-season-critic:<scope>:r<round>:g<gen>:a<attempt>` (a fresh id per
  content attempt); Opus, `dramabox-llm`, the frozen schema `SEASON_CRITIC_SCHEMA_TEXT`; the request persisted before any POST.
- **The read phase — `critic_request(tx, store, payload, *, attempt, previous_findings)`**: the pin resolved by its
  PINNED version (`resolve_critic_prompt`: a missing pin or one naming another prompt is `SchemaInvalid`, a hash that is not
  the registry's is `Conflict` — both before any model call); the intake (hash-pinned); the scope's CURRENT records through
  `finalization.load_finalization_inputs(..., require_season_report=False)` — the same read finalization makes (P5's module
  gained that one keyword: a scope on its first critic round has no season report yet). The prompt's name index is **B4's
  own `build_cast_index(...).names`** (characters, extras roles AND locations — a key declared twice inside one field is
  refused by name). Nothing clock-, version- or record-id-derived enters the prompt.
- **The LLM findings — `llm_season_findings(output, inputs)`**: every target validated BY NAME against the records the prompt
  carried. `kind: episode` needs an `episode_number` inside the LOCK authority's count and persists as `("pack", "<n>")`;
  `debt` / `character` / `section` / `seam_thread` need a `ref` that is a `debt_id` of the bound ledger, a character key of
  the cast (the promoted ones included), a section path of the current bible or a seam thread — persisted as `("season",
  <ref>)`, the episode it is in riding the evidence. Anything else raises `SeasonCriticOutputInvalid` with ONE NAMED error
  per fault — never a guessed or re-aimed target (L14). The rule id is the model's, normalized as B4's episode critic does;
  the report prefixes it `llm-`.
- **Phase 1 — `build_season_critic_handler(...)`**: the content-attempt ladder outside any completion transaction — 1 initial +
  2 repair = 3 (C-N9). A gateway-invalid document (`LlmCallFailed`) and an output naming an unknown target are both invalid
  CONTENT attempts: a new `logical_call_id`, the refusal named on the next attempt's prompt as a value line. After three:
  `Failed("SEASON_CRITIC_INVALID")` → `BLOCKED (failed)`. The runtime maps the step's signals verbatim (`LlmWait`,
  `LlmDeferred`, `LlmBlocked`, `LlmLeaseLost`); none reaches the completion. A recovered dispatch re-renders every earlier
  attempt from its STORED output, byte for byte (L16).
- **Phase 2 — `complete_season_critic(...)`**: ONE transaction — `#2a` the scope track FOR UPDATE → the fence → **`#4`
  `seasons` FOR UPDATE** (this completion may advance planning or open a gate: it finalizes inline, P7) → the documents read
  under the lock → **the standing check** (the bible, the packs and the seam must still be the records the prompt rendered
  over, else `SeasonChangedInFlight`, code `SEASON_CRITIC_INPUT_CHANGED`) → the deterministic season rules
  (`season_rules.critique_season`, under the effective tiers) with the LLM findings added last → `#5` `finish_in` → the
  season report (`critic:<scope>:season`, next version; L27-guarded) → the read-back → the fault probe last. The result
  carries the round facts (OR-2 A): `round`, `generation_round`, `repair_origin`, `authorized_episode_numbers`,
  `critic_version`, `attempts`, `findings`.
- **The replacement retry:** `enqueue_critic_replacement` / `bind_critic_replacement` — a fresh generation identity (fresh
  call ids), an unchanged `logical_work_id`, `replaces_job_id`, the failed job's `causation_id` preserved, the SAME critic
  round, origin and authorized set, the same pin; bound in **both compositions that bind story factories** (`world.py`,
  `api/compose.py`; the production composition binds no story factory — B2's and B3's recorded gap).
- **Composition:** `handlers.py` registers the handler on the composed `story_step` over the composed gateway;
  `world.runtime`'s `v3_job_types` declares `story_v3.season_critic` — every `story_v3.*` type B1 registered now has its
  handler. `S/core/jobs.py`, `S/workers/runtime.py`, `S/llm/step.py`, `S/core/v3_gates.py` and `S/core/v3_approvals.py`
  are untouched.

**Red** — the FINAL test file on a pristine `git archive` export of `b0fc6cd` (P5; `microdrama` proven to load from the
export; `red-p6`, re-run on the final file as `red-p6-final`): **the base has NO ENTRY POINT** —
`ImportError: cannot import name 'season_critic' from 'microdrama.story_v3'` at collection. No behavioural red is possible
for a new module; none is claimed. **The two shared rows are behavioural reds on the same export** (`red-p6-rows`, 2
failed): B4's `test_the_plan_job_becomes_claimable_once_its_handler_is_registered` — `assert 'story_v3.season_critic' in
frozenset({'story_v3.bible', 'story_v3.plan_episode', 'story_v3.promote_profile', 'story_v3.propose'})`; the T029
invariant — `the handler registry must cover every frozen job type exactly`.

WIP: `wip/b5-p6-red` (`826066d`, parent `b0fc6cd`).

**Green (the worktree).** `X/integration/v3/test_story_v3_season_critic.py` — **26 tests** (`p6-final-a` 9, `p6-final-b` 15 — its one
failure rewritten into two tests, both green in `p6-green-g` beside L12). The read-only cases share the module-scoped `canon` and
`failed_critic` (one planned season each); every case that drives the job builds a season of its own:
- **the happy path** — through the composed lane with nothing scripted: the claim submits the call and the job parks
  (`WaitExternal`) — **no completion-transaction write** (the B5-5 boundary: a wait) — then the polls settle the lane's own
  mock; ONE season `CriticReportV3` at `critic:<scope>:season` (a clean season: an honest empty list), `COMPLETED_IN_TX`,
  exactly one `job.succeeded` (B-T6 l), the stored output exactly the lane's mock over ITS frozen request, and a replayed
  completion on the dead context refused by the shipped seam — the findings version never rewritten;
- **the B5-5 boundary, the other signals** — a provider-reason deferral (a gateway that cannot be reached; a
  `PROVIDER_RATE_LIMITED` refusal) parks the job as `WAITING_PROVIDER` and a lease loss is refused by the step's own guard
  (`LlmLeaseLost`, nothing frozen) — each with no findings version, no plan or promotion job, no edge, no gate, and the SAME
  call id completing afterwards;
- **the content-attempt ladder (C-N9)** — a truncated document, then two outputs naming an unknown target: three call ids,
  each refusal on the next prompt as a value line, **never a repair round** (the 24 plan jobs are the initial round's, no
  carrier, nothing written), then `FAILED` → `BLOCKED (failed)` through `planning_waits` (L21);
- **an LLM finding naming an unknown target is an invalid attempt** — the validator: every kind accepted with its persisted
  target, ten refusals each with its NAMED error (an episode past the count or 0, a missing episode number, an unknown debt,
  character, section, seam thread, a foreign kind, a missing ref, an out-of-range episode on a debt), one error per fault,
  a non-list, a non-object, blank evidence, the evidence bound, the `llm-` prefix;
- **`QUOTA_5H`** → `RETRY_WAIT` with `retry_at`, the scope's wait `WAITING_QUOTA`, nothing written, the same call id
  completing once the window reopens (B-T6 c);
- **the fence (L6, B-T6 e)** — a stale result is never written as current (`CANCELLED` / `STALE_CONTENT`, the settled call
  kept as evidence); the composed step fences a repair attempt before another model call begins;
- **a season that changed while the call was in flight** — the poll would re-freeze DIFFERENT bytes and A0's idempotency
  rule refuses it: `NEEDS_RECONCILIATION` with the call in flight, nothing written; the reconciler settles the call from
  its own frozen request; the replay is refused again and now RECORDED (`FAILED` / `IDEMPOTENCY_CONFLICT`,
  `BLOCKED (failed)`); the Retry critiques the season that stands; and the completion's own standing check (the line behind
  it, for a change that leaves the bytes alone) refuses by name with `changed_episodes`;
- **the name lock (L5)** — a worker whose name-lock connection dies right after its result settled: `WorkerOwnershipLost`
  raised through `finish_in`, never `lease_guard`; no finish, nothing written;
- **L12** — an in-flight repair call is polled and settled FIRST, then the completion's fence refuses;
- **replays and crashes** — a mid-call crash resumed by `logical_call_id` with one accept (B-T6 a); a recovered handler
  re-renders the frozen bytes (L16); death at the commit boundary after the settled output → lease expiry → a fresh claim
  replays it with NO second model call and completes exactly once, the finding carried into the report (L10, B-T6 j); death
  after submit and before parking → quarantine → the composed reconciler `DONE_SETTLED`, never `VANISHED_UNKNOWN` (L24);
- **the prompt pin (OB-3, L7)** — the registered v1 text, a byte-exact render over the real records; a missing pin, a pin
  naming another prompt and a tampered pin refused by name with nothing frozen; a LATER registered version renders that
  version's text; and through the runtime a job without a pin (a pre-B5 deployment's) fails by name before any call;
- **the replacement retry (L3, L4)** — fresh call ids, the unchanged work id, `replaces_job_id`, the preserved cause, the
  same pin; a Retry double-click creates one replacement; both compositions bind it; **a retry never resets the repair
  counters** (a round-3 automatic critic job fails; its replacement keeps round 3, `automatic` and its set `(2, 3, 4)`;
  no round 4);
- **the lane (L2)** — a worker built from nothing polls a call an earlier worker submitted (never accepted twice); an
  unscripted call completes for the season-critic kind.

`X/integration/v3/test_lock_order.py` (B-T6 m) — `test_b5_critic_completion_chain_conforms_with_no_lo1_or_lo5_event` (the
REAL completion under the enforce-mode tracer: `#2a` → fence → `#4` → `#5` → the L27-guarded report → the read-back) and
its negative control `test_the_season_row_locked_after_the_job_row_is_an_lo1_inversion` (the `#4`-before-`#5` clause).

**The re-run list** (alphabetical, seven batches): `test_completion_seam.py`, `test_runtime_lanes.py`,
`test_story_v3_bible.py` — **51 passed** (`p6-rerun-a`); `test_b4_end_to_end.py` — **14 passed** (`p6-rerun-b`);
`test_b_t5_planning_role.py` — **15 passed** (`p6-rerun-c`); `test_story_v3_plan_episode.py`, `test_v3_episode_join.py` —
**86 passed + B4's flipped claimability pin** (`p6-rerun-d`, the pin green as `p6-rerun-h`); `test_b3_end_to_end.py`,
`test_story_v3_claim_availability.py`, `test_v3_story_lock_binding.py`, `test_v3_season_critic_prompts.py` — **67 passed**
(`p6-rerun-e`); `X/unit/pipeline/` — **160 passed** (`p6-rerun-f`); `X/unit/llm/` + `X/unit/workers/` — **169 passed**
(`p6-rerun-g`).

**Shared test files (listed rows):**
- `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction is EMPTY and its positive set pins
  `story_v3.season_critic` (every job type has exactly one handler);
- `X/integration/v3/test_story_v3_plan_episode.py` — `test_the_plan_job_becomes_claimable_once_its_handler_is_registered`
  said `season_critic not in` the composed runtime's declared types "until B5": flipped to `in`;
- `X/integration/v3/test_b4_end_to_end.py::_composed` and `b4_support.composed_plan` — B4's chains compose the critic
  handler OUT (they pin the critic job QUEUED after further cycles and predate B5's handler); the chain THROUGH the critic
  is B5's own proof (`b5_support.composed`);
- `X/integration/v3/b5_support.py` — `composed(world)` (the staging worker's two calls WITH the critic), `critic_world`,
  `critic_invocation`, `critic_calls`, `stored_season_report`, `cancel_critic_job`, `enqueue_critic`, `claim_critic`,
  `fail_the_critic`, the module-scoped `failed_critic` fixture; the autouse OB-3 oracle covers that fixture's database.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all four red:

| # | Guard reverted (`season_critic.py`) | Its test went red |
|---|---|---|
| 1 | the completion's fence (expected := the row's CURRENT revision) | `test_a_stale_critic_result_is_never_written_as_current` — 1 failed |
| 2 | the unknown-target rule (any `ref` accepted) | `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt` — 1 failed |
| 3 | the replacement's generation identity NOT advanced | `test_the_operators_retry_routes_through_the_critic_replacement_with_fresh_call_ids` — 1 failed |
| 4 | the standing check | `test_the_completion_itself_refuses_findings_made_over_content_that_no_longer_stands` — 1 failed |

`make lint` — "All checks passed!" / "797 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146
schemas, 118 valid and 190 invalid examples; OK". Untouched and byte-identical to P5: `S/core/`
(in full), `S/workers/`, `S/llm/`, `S/contracts/`, `S/story_v3/store.py`, `demands.py`, `tiers.py`, the registered prompt
modules, `M/`.

**Found in the build (fixed before the commit).** (1) The read phase first named the cast with the episode critic's
`_names` — the season prompt also names LOCATIONS (the first green run: `no key is known for the location demand …`); it
now uses B4's own cast index. (2) "The season changed while the call was in flight" is refused TWICE, and the first line is
not B5's: A0's idempotency rule refuses the re-freeze of a `logical_call_id` with different bytes (the critic renders every
episode), so the job first goes `NEEDS_RECONCILIATION` and is recorded `FAILED` / `IDEMPOTENCY_CONFLICT` only after the
reconciler settled the call — the completion's standing check is the line behind it; the test was written for the second
line alone and rewritten for the real flow. (3) A gateway-invalid attempt's provider operation settles `FAILED`, not
`SUCCEEDED` (an assertion corrected). The rest were test-authoring faults of the first runs: the module alias shadowing a
fixture, the `provider_operations` join key, a dict where a `PromptRef` was required, a non-asserting read for "no report".


## PB-13 narrowing — a fix commit after P6 (`093bd3a`)

**Found at P7's preparation, against the brief's own end to end.** P3 lifted EVERY appearing promoted presence to a CRITICAL
`season_promoted_psychology_missing` (its report flagged the reading under "Pending-ruling items" 9). The unscripted season's
extras role `market-crowd` is visible `BACKGROUND` in every episode and never speaks, so it meets the `TWO_EPISODES` trigger
and the season critic's promotion plan is never empty on such a season; under the broad reading its finalization would open
STORY LOCK blocked by 24 CRITICALs and **B-T9's Approve (P13, "through the staging app's own route → N episode rows and
`STORY_LOCKED`", with no scripting) could never pass.** Three sources name the catch a promoted SPEAKER — phase-B B-T8 e
("a newly promoted speaker with missing psychology/profile data is caught by finalization's post-promotion
re-validation"), this brief's P3 row ("a newly promoted speaker with no psychology entry is caught here") and its P5 row
("missing psychology for a newly promoted speaker is first reported during finalization"). The rule now reads as they do:
**the lift to CRITICAL needs the promoted role to SPEAK in the episode** (a line on or off screen — `season_rules._speaks`);
a promoted presence that only APPEARS keeps B4's MAJOR `episode_psychology_missing`, exactly as a bible character's does. No
design changed: the note's `[b5-8]` carries the correction; pending-ruling item 9 is restated. This is the one place a
committed rule of this build moved after its package, and it is called out for the review.

**Red** — the two adjusted tests on the PRE-FIX source (`red_overlay.sh`: the tests of `093bd3a` over the source of
`fd009f1`, `microdrama` proven to load from the export; `red-pb13`, **2 failed — behavioural**):
`test_v3_season_rules.py::test_a_newly_promoted_speaker_with_no_psychology_entry_is_caught_under_the_effective_tiers` —
`assert [('season_pro…ITICAL'), …] == [('episode_ps…'MAJOR'), …]` (the silent appearances lifted on the base);
`test_v3_story_lock_binding.py::test_finalization_persists_the_post_promotion_findings_and_binds_that_report` — `assert 24 == 1`.

**Green (the worktree):** P3's test — the silent promoted presence is B4's MAJOR in all 24 episodes, the role speaking in
episode 3 (off screen, through B4's real assembly) is CRITICAL there and only there, and the pre-promotion view of the same
season finds nothing for it; P5's test — the promoted role speaks in episode 5: ONE CRITICAL first reported at finalization
and 23 MAJOR. `test_v3_season_rules.py` — **37 passed** (`pb13-green-c`); the P5 test — 1 passed (`pb13-green-b`).
**Mutation check:** the speaking condition dropped (appearing lifted again) → the P3 test red (`mut-pb13-appearing-lifted`).
`make lint` — "All checks passed!" / "797 files already formatted".

## P7 — the continuation joins: the promotion caller, the promote fan-in, the automatic repair chain

**As built.** `S/story_v3/season_join.py` (new); the note's pins are `[b5-22]`–`[b5-28]`. OR-2 A and OR-4 A (the ceiling
reading) as ruled.
- **What the critic's completion continues with** (`critic_outcome`, decided over PERSISTED facts before the finish, so the
  job's own result carries it): a `human-revise` round settles (`SETTLE_HUMAN`); a round whose cause is the re-plan that
  stopped an automatic round at its cap settles (`SETTLE_OVER_CAP` — `caused_over_cap` reads the persisted decision through
  the critic's CAUSE); a round naming no pack in a CRITICAL settles (`SETTLE_CLEAN`); with the budget spent it settles
  (`SETTLE_BUDGET`: `automatic_rounds_used` = the scope's SUCCEEDED `story_v3.season_critic` jobs whose carrier says
  `automatic`, plus the completing one — two automatic repair rounds at most, and a failed critic's replacement never
  counts twice). Otherwise ONE repair round: `enqueue_repair_member` → B4's own `_enqueue_member` (one formula for the
  planning round, the key and the carrier), `causation_id` = the critic job's id. A settled round plans the promotions over
  the current packs and the already-promoted keys (B3's `build_promotion_plan`); an empty plan finalizes inline.
- **The promotion caller** (`enqueue_promotions`): one `story_v3.promote_profile` job per planned entry in B3's reference
  shape, `round` = the bible's producing round through durable provenance (`bible_producing_round`), `causation_id` = the
  critic job's id. Idempotent per (role, producing round, generation identity); a CANCELLED job (no Retry path) is never
  deduped onto — the scope's generation identity advances once and the job stands under a fresh key.
- **The bible's producing round — where the tier-only association is recorded** (a pending-ruling item, now pinned
  `[b5-26]`): no table and no record field. An additive optional step-input carrier, `_BibleProvenanceFields`
  (`bible_version_written` / `bible_producing_round`, both or neither) on `PlanEpisodeStepInput` and `SeasonCriticStepInput`;
  the join propagates it to every later member and to the terminal critic. The resolver answers (1) a SUCCEEDED bible job
  naming EXACTLY that version → its round; (2) else the recorded association; (3) else the named error `the current bible
  version has no producing round` — never a guess.
- **The promote fan-in and the `#4` predicate** (`complete_promoted_profile`, B3's completion at its named seam point):
  the round's members are the scope's profile jobs sharing the completing job's `causation_id` when that cause is a
  season-critic job (`profile_round_cause`); a job with no such cause is `no_b5_round` and completes exactly as B3 built
  it. **"May finalize"** is a PLAIN read of the round's other members under the already-held `#2a` row, BEFORE any job
  lock; `#4` (`seasons` FOR UPDATE) is taken only when it reads finalizing (LO-1); after `finish_in` and the read-back the
  authoritative read re-evaluates and the last member runs `finalize_in` inline; a completion that became finalizable
  without `#4` fails closed (`Conflict`). The fault probe sits BELOW the join (B5 moves B3's hook).
- **The ONE join's automatic branch** (`episode_join.continue_repair`, reached from B4's `continue_round` by one additive
  keyword; B4's rule is untouched for the initial and the `human-revise` rounds): the ledger is read over the round's
  ENQUEUED members (`enqueued_members`) — never over the ceiling, a survivor being no member; any PENDING or BLOCKED
  member continues nothing; else the completing member's PERSISTED decision names the one continuation. The decision
  itself (`stopping_decision`) is made under the held `#2a` row BEFORE the finish, over the candidate this completion is
  about to install. **Found in this session and fixed before the commit:** the first draft read the ledger over "the
  ceiling's members up to this one", which let the EARLY member of a side-by-side round end it while its sibling was still
  live (a second terminal in one order, and B4's three join tests red). A production round is serial (one live member), but
  the join now waits for side-by-side members as B4's does and the LAST completion carries the one terminal in either
  order — pinned `[b5-28]`, proved by `test_a_late_member_of_a_side_by_side_round_never_produces_a_second_terminal` and
  mutation check 8; **B4's `test_v3_episode_join.py` is green UNEDITED (45)**.
- **Result shapes (OR-2 A, in the job rows):** the critic's `continuation` (`repair` | `promotions` | `finalization`) and
  `finalization`; a profile job's `round_join` (`no_b5_round` | `pending` | `blocked` | `finalizing`) and `finalization`;
  an `automatic` member's `repair_decision` (`member` | `critic` | `over_cap`, with the ceiling and the preview).

**Red** — the FINAL test files on a pristine `git archive` export of `093bd3a` (HEAD; `microdrama` proven to load from the
export: `red-p7-join-a2.provenance`): **`red-p7-join-a2` 9 failed, `red-p7-join-b2` 14 failed — all 23 red.** The module
under test is imported LAZILY in the test file, so it collects on the base (the base HAS the three completions this
package extends — B4's episode join, B3's profile completion, P6's critic completion) and every red line is a failing
assertion on what they persist, never an import error:
- **13 — `AssertionError: no continuation was persisted: {'round': 1, 'attempts': 1, 'findings': [], 'repair_origin':
  None, 'critic_version': 1, 'generation_round': 1, 'authorized_episode_numbers': []}`** (the base's critic continued
  nothing): `test_one_promotion_…`, `test_a_profile_completion_that_is_not_the_last_member_…`,
  `test_two_concurrent_last_promote_…`, `test_death_after_the_join_…`,
  `test_a_failed_or_stale_cancelled_profile_sibling_…[failed|cancelled]`, `test_a_pack_naming_critical_…`,
  `test_each_invalidated_dependent_…`, `test_the_repair_counters_…`, `test_a_human_revise_round_never_expands`,
  `test_a_failed_or_cancelled_required_member_…[failed|cancelled]`, `test_a_scoped_round_stops_at_its_last_member[BIBLE]`;
- `test_a_profile_job_with_no_b5_cause_…` — `assert None == 'no_b5_round'`; `…provenance[unrecorded]` —
  `assert 'SUCCEEDED' == 'FAILED'` (the base never looked for a producing round, so it neither refused nor guessed);
  `test_a_scoped_round_stops_at_its_last_member[PLANNED]` — `assert 0 == 1` (the base's critic enqueued no promotion);
- `test_six_affected_episodes_replan_…`, `test_the_impact_preview_is_persisted` — `AssertionError: [(1, 'SUCCEEDED')]`
  (no repair member was ever enqueued);
- **4 — `AssertionError: no stopping decision was persisted: {…}`**: `test_a_late_member_…[ascending|descending]`,
  `test_two_concurrent_completions_of_the_last_two_members_…`, `test_a_completed_member_is_never_replanned_by_replay`;
- `…provenance[recorded]` — **no entry point on the base**: its own `SeasonCriticStepInput` refuses the carrier the decision
  writes (`ValidationError: Extra inputs are not permitted` — `bible_version_written`, `bible_producing_round`), so the
  resolver cannot be reached there.

**The listed rows in the other files are behavioural reds on the same export:** `red-p7-rows-a` — 2 failed: the critic file's
happy path and retry case, `assert {'round': 1, …} == {'round': 1, …}` (the base's critic result carries no `continuation`);
`red-p7-rows-b2` — 2 failed: the two lock-order cases that start from a promotion, `assert 0 == 1` (the base's critic
completion plans no promotion, so the fan-in they prove is never reached; the third is `assert 0 == 2`, `red-p7-rows-b`). P6's
own `test_b5_critic_completion_chain_conforms…` matches the same `-k` and passes there, as it should — P6 is on the base.

WIP: `wip/b5-p7-red` — `923c034` at the first red run, re-pointed to `f80048f` (parent `093bd3a`) once the test files
were final; the red lines above are from the FINAL files.

**Green (the worktree).** `X/integration/v3/test_v3_season_join.py` — **23 tests** (`p7-g1` 8, `p7-g5` 5, `p7-g4` 7,
`p7-g2` 1, `p7-g8` 1; the five first-run failures were test-authoring faults, below):
- **the promotion caller and the fan-in (B-T8 c, d; B-T6 i, j, k)** — one promotion → exactly one pinned `promote_profile`
  job (its work id, the critic job as its cause, the bible's producing round, the generation identity and intake ref, B3's
  semantic key), the LAST member finalizes inline, and a later critic round plans nothing for a role already promoted
  (exactly one promotion job ever, one activation); **B-T8 d through a REAL promotion**: the role's `EXTRAS_ROLE` demand
  is ONE `CHARACTER` demand with lineage (`merged_from_role_key`) and the role's own usage — the minter's CHARACTER id,
  never its EXTRAS_ROLE id — and no `EXTRAS_ROLE` demand remains; the first completion of a two-member round is `pending`
  and finalizes nothing; **two concurrent last-promote completions → exactly one finalization**; **death at the commit
  boundary below the join → recovery replays the settled output with no second model call and finalizes exactly once**
  (L10); a FAILED or a stale-CANCELLED sibling is `blocked` and never satisfies the join, the failed one's Retry
  completing → exactly one finalization, and a CANCELLED one is never deduped onto by a later round (a fresh key, the
  identity advanced once); a profile job with no B5 cause is `no_b5_round`; the producing round through provenance, both
  halves;
- **the automatic repair chain (B-T7 e; OR-4 A)** — the range is a CEILING (episode 5 survives and is never enqueued);
  each invalidated dependent re-plans in order until a survivor ends the chain (2 → 3, then a critic); six re-plan and the
  seventh is previewed, never enqueued; **the impact preview is PERSISTED** (L15: in the stopping member's own result, read
  back through the critic's cause, carried into the next report in the pinned grammar — and the gate OPENS with that report
  bound); **the repair counters key on persisted rounds** (two automatic rounds, a failed critic's Retry never counts
  twice, then `SETTLE_BUDGET` with the finding standing); a `human-revise` round never expands (and its plan members keep
  B4's rule: no stopping decision); a FAILED or a CANCELLED required member blocks the join, the failed one's Retry resumes
  it with the counters unchanged (B-T6 k); two concurrent completions → exactly one critic job (B-T6 i), also in either
  sequential order; a completed member is never re-planned by replay (L3); the same scoped round stops at its last member
  in `BIBLE` and in `PLANNED` alike (L20).
- **The rows in other files:** `test_lock_order.py -k "b5_ or season_row_locked_after"` — **5 passed** (`p7-g6`, and again
  as `p7-g9`/`p7-g10` after the probe was rebuilt, below); `test_story_v3_season_critic.py -k "happy_path or counters"` —
  **2 passed** (`p7-g7`).
- **The re-run list:** `test_v3_episode_join.py` — **45 passed** (`p7-rerun-a2`, B4's file unedited);
  `test_story_v3_plan_episode.py` — **42 passed** (`p7-rerun-b`); `test_story_v3_promote_profile.py` +
  `test_completion_seam.py` — `p7-rerun-c1` 32 passed + B3's whole-result pin (the listed row below), re-run green as
  `p7-g11`; `test_b3_end_to_end.py` — **13 passed** (`p7-rerun-c2`); `test_story_v3_bible.py` — **28 passed**
  (`p7-rerun-d`); `test_b4_end_to_end.py` — **14 passed** (`p7-rerun-e`); `test_b_t5_planning_role.py` — **15 passed**
  (`p7-rerun-f`).

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all nine red:

| # | Guard reverted | Its test went red |
|---|---|---|
| 1 | `#4` taken by EVERY profile completion (the predicate lifted) | `test_b5_a_profile_completion_that_is_not_the_last_member_takes_no_seasons_row` and B3's `test_b3_profile_completion_never_takes_the_season_row` — 2 failed (`mut-p7-rank4-always2`) |
| 2 | `#4` never taken | `test_b5_finalizing_profile_completion_takes_the_season_row_and_conforms` — 1 failed (`mut-p7-rank4-never3`) |
| 3 | a failed sibling no longer blocks the fan-in | `test_a_failed_or_stale_cancelled_profile_sibling_…[failed]` — 1 failed (`mut-p7-fan-in-blocked-off3`) |
| 4 | a pending sibling no longer waits | `…not_the_last_member…` and `…two_concurrent_last_promote…` — 2 failed (`mut-p7-fan-in-pending-off`) |
| 5 | the automatic branch off (B4's rule: every member of the ceiling) | `test_a_pack_naming_critical_…range_is_a_ceiling` — 1 failed (`mut-p7-stopping-decision-off`) |
| 6 | the over-cap preview its cause persisted, ignored | `test_the_impact_preview_is_persisted` — 1 failed (`mut-p7-over-cap-cause-off`) |
| 7 | the automatic-round budget never spent | `test_the_repair_counters_key_on_persisted_rounds` — 1 failed (`mut-p7-repair-budget-off`) |
| 8 | the ledger narrowed back to "the ceiling's members up to this one" | `test_a_late_member_…[ascending]` — 1 failed (`mut-p7-ledger-narrowed`) |
| 9 | a tier-only bible version's recorded producing round, ignored | `…provenance[recorded]` — 1 failed (`mut-p7-provenance-recorded-off`) |

**Check 2 was GREEN on its first run — the probe was blind, and it was rebuilt.** The previous session's positive control
for `#4` held the `seasons` row `FOR UPDATE` and asserted the completion was still alive after three seconds. That cannot
tell "waiting on the lock" from "working", and the fail-closed line keys on the predicate, not on the lock taken: with `#4`
skipped the completion simply went on finalizing and passed. The probe now **observes** the completion blocked on the
holder's own session (`pg_stat_activity.wait_event_type = 'Lock'` and the holder's pid in `pg_blocking_pids` — A2's
`test_budget_concurrency` probe, narrowed to one holder; never a timer). That still passed under the mutation: the
activation INSERT finalization makes takes an implicit KEY SHARE on the same `seasons` row, so the thread blocked on the
holder either way. The hold is therefore `FOR NO KEY UPDATE` — an explicit `FOR UPDATE` conflicts with it, a foreign key's
implicit share does not — so the completion can be observed waiting at `#4` ITSELF. Green unmutated (`p7-g10`), red
mutated (`mut-p7-rank4-never3`).

**Shared test files (listed rows):**
- `X/integration/v3/test_story_v3_promote_profile.py` — `test_the_promoted_profile_completes_through_the_seam`: its
  whole-result pin gains `"round_join": "no_b5_round"`. The brief asks that the result name why nothing finalized, and a
  profile job with no B5 cause finalizes nothing — exactly as B3 built it (its other 32 assertions in the file unchanged).
- `X/integration/v3/test_story_v3_season_critic.py` — the happy path and the retry case: the critic's result carries its
  `continuation` (`promotions`, the extras role), the gate opens only when the promotion completes, no re-plan.
- `X/integration/v3/test_lock_order.py` — three cases appended beside B3's: the finalizing profile completion takes `#4`
  before `#5` and conforms (no LO-1/LO-3/LO-5 event; the observing positive control), the non-last member takes no
  `seasons` row, the critic completion that finalizes inline conforms. **B3's
  `test_b3_profile_completion_never_takes_the_season_row` is green UNEDITED** — its job is outside any B5 round, which is
  exactly the re-pin ("no `#4` unless it may finalize"); mutation check 1 turns it red.
- `X/integration/v3/b5_support.py` — `profile_jobs`, `script_architect`, `show_second_role`, `renumber_beats`,
  `two_role_scope`, `live_critic_job`, `drive_critic`, `claim_profile`, `profile_ids`, `complete_profile`, `run_together`,
  `story_lock_state`, `SECOND_ROLE`.
- `X/integration/v3/test_v3_season_join.py` — **B4's tests needed no edit**: the three the first ledger flipped
  (`test_a_later_rounds_terminal_…`, `…_built_on_a_predecessor_…`, `…_does_not_complete_before_its_own_predecessor_…`) are
  green as committed.

**Test-authoring faults of the first green runs (each fixed before the commit, none a product fault):** a `cast_id` call
with a season id where a scope was due (B-T8 d's id comparison — now the minter's CHARACTER id, asserted unequal to the
EXTRAS_ROLE id); the bound report is the NEXT version after the critic's (finalization's post-promotion re-validation
rewrote it, PB-13) and carries the §6.1 recap CRITICAL beside the two carried ones; the real claim takes the OLDEST queued
job, so side-by-side contexts are claimed in enqueue order; a terminal critic's cause is its last MEMBER's job, not the
round's; two live critic jobs where one was due (the initial critic gives way first).

**B-T8 b, d and the join clauses, B-T7 e, B-T6 i/j/k (B5's joins), L3, L10, L15, L20, L21** are mapped in the clause tables
below from this package's cases. **"The blast radius is on the read model while a round runs"** (listed under P7) is the read
model's own case and lands with P12 (`test_v3_story_lock_view.py`), which builds that surface.

**Deviations (recorded):**
1. **The join's bible member lands with P11**, the package that builds the scoped `story_v3.bible` round and its cases
   (the brief names the member under both P7 and P11; it cannot be exercised before the round exists). The carrier and the
   stopping decision — the rest of P7's share of the join — are here.
2. **The side-by-side rule of an automatic round** (`[b5-28]`): the brief's OR-4 text decides at each member's completion
   whether the NEXT episode is required; it does not say what a second live member of the same round does. B4's helper
   can enqueue one (a fan-out); production never does. The join waits for it and the last completion carries the terminal —
   B4's own discipline, kept.
3. **The provenance carrier's locus** (`[b5-26]`): the brief's pending item, built as the first option it names — an
   additive optional step-input carrier, no table, no record field. P10's decision transaction writes it.

**Findings (recorded, not fixed):**
- A hand-enqueued `automatic` round whose authorized set is not a contiguous range (B4's helper's shape; the contract
  admits it) ends with ONE terminal but carries, in each member's result, a stopping decision computed from that member's
  own episode — true of the round, not of a chain that would have stopped earlier. No production producer creates the shape.
- A role whose promotion job still stands under an OLDER bible round (queued, or failed awaiting its Retry) is planned again
  by a critic round over a NEWER bible version: the semantic key carries the producing round, so a second job is enqueued
  and the profile is written twice (v1, v2) with a re-finalization. Benign (idempotent finalization), noted for P11's
  scoped-bible round, which is the only producer of a later bible version before STORY LOCK.
- `run.sh`'s finished-unit hand-off never matched (systemd appends `.scope` to a `--scope` unit's name), so a chain's next
  batch was refused at random while the previous unit lingered — the cause of the refused `c`/`d`/`e` and `c1` batches in
  sessions 2 and 3. Fixed in this session's chain scripts (`prev="b5-run-<name>.scope"`); a tooling note, no product effect.

`make lint` — "All checks passed!" / "799 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118
valid and 190 invalid examples; OK" — unchanged (`p7-lint3.log`, `p7-contracts3.log`). Untouched in `S/core/`, `S/workers/`, `S/llm/`,
`S/story_v3/store.py`, `demands.py`, `tiers.py`, `bible.py`, `bible_critic.py`, the registered prompt modules and `M/`.

**Hand-off seam points from P7** (the next packages build on these):
- `season_join.critic_outcome(tx, scope=, payload=, findings=, episode_count=, stopped_over_cap=)` — what a critic round continues
  with; `season_join.enqueue_promotions(...)` — the promotion caller; `season_join.read_promotion_ledger` / `promotion_join` /
  `profile_round_cause` — the fan-in; `season_join.enqueue_repair_member(...)` — a repair round's first member (P11's Revise round
  enqueues ITS first member the same way, through B4's `_enqueue_member`); `season_join.enqueue_critic_round` is P11's to add beside
  them (the brief's name): today's terminal enqueue is `episode_join._enqueue_season_critic`;
- `episode_join.continue_repair` / `enqueued_members` — the ONE join's automatic branch (P11 adds its bible member);
- `season_join.bible_producing_round(tx, scope=, bible_version=)` and the carrier `_BibleProvenanceFields` — P10's tier-only Revise
  stamps `bible_version_written` / `bible_producing_round` on the critic job it enqueues;
- the result shapes above — what P12's read model reads for `round` and `impact_preview`.

## P8 — the STORY LOCK handler, `reopen_v3_gate` at STORY LOCK, the registration

**As built.** `S/story_v3/story_lock.py` (new) — `StoryLockHandler`, `parse_revise`, the unit-id helpers and
`register_story_lock_handler`; one added function in `S/story_v3/finalization.py` (`document_binding_sha256`); the three compositions'
registrations; `commands.py::_reopen_action` made gate-aware. The note's pins are `[b5-29]`–`[b5-32]`.
- **`binding()`** refuses a non-null `extension_id` FIRST (`GATE_NOT_READY`, before any season document is read — OB-12), then
  recomputes the §2.1 hash through P5's `current_binding` over the scope's CURRENT records and returns the units in this order: one
  `EPISODE_PLAN` per pack, one `BIBLE_SECTION` per section of the current bible (its own order), the `SEAM`, one `TIER` per key of the
  effective tier table (sorted) — every id through B1's `v3_story_record_id` (fact 4). `conditions()` returns `[]` (PB-11).
- **Approve** (`_approve`), in order: (a) no open CRITICAL in the CURRENT season report; (b) the activation's hash is the recomputed
  one AND the binding document under the scope's current fence has that member hash; (c) the document's tier table equals the
  effective table (re-asserted); then the bound packs — read at the versions the document names, each the scope's current pack — are
  exactly `1..N`; `create_v3_episodes_in(count=N, binding_count=len(bound packs), binding_hash=…, now, correlation_id)` at the
  helper's DEFAULT caps — **two independently derived values** (fact 6), RUN, never pre-checked (d); one
  `v3_episode_story_bindings` row per episode (`content_revision` = the new episode track's fence read back, zero;
  `story_lock_scope_revision = binding.decision_revision`, the pre-decision revision r); every new episode read through
  `read_episode_story` in the same transaction; `advance_planning_for_decision(PLANNED → STORY_LOCKED)`;
  `record_lock_approval(…)` (before A1's step 9 bumps the fence). Every refusal raises inside the decision transaction: the
  recorder's rows roll back with it, the activation stays open.
- **Revise** (`parse_revise`, the refusals): every note names at least one target (the untargeted note of a mixed command refuses
  the WHOLE decision); a note that names a `TIER` target names tiers only, and its body is the requested tier as the bare value;
  two tier notes asking different tiers for one key are refused; two notes on one unit are allowed (it regenerates once).
  **A Revise that passes every check is, in this package, refused whole (`NOT_AVAILABLE`, fail closed — `B5-ROUND-MEMBERS`):**
  its round members are P10's (the synchronous tier update) and P11's (the regeneration rounds), which replace that line. So S2's
  "a repeated Revise replays" and S3's "Revise succeeds beside a refused Approve" land with P10; Reject is proved here.
- **Reject** — nothing beyond A1's row.
- **`reopen_v3_gate`** (B2's command, the listed rows in `commands.py`): guard (a) admits `STORY_LOCK` beside the LOCK gate, each
  at its own re-entry state (`PROPOSED`, `PLANNED`); guard (g) asks the registry for the gate's handler; **the plain-read owner
  probe moved ABOVE the `#2` track lock** (A1's `decide` order — a foreign season takes no lock); guard (e) at STORY LOCK refuses
  while any `story_v3.plan_episode` / `story_v3.bible` / `story_v3.season_critic` / `story_v3.promote_profile` job of the scope is
  live or awaiting reconciliation (`STORY_LOCK_ROUND_JOB_TYPES`); the effect asks the registry for the gate's handler — never a
  handler built in the command.
- **Registration** — `register_story_lock_handler(registry, tracks, jobs, db, clock=)` at each of the three `build_b2_gate_registry`
  sites (`pipeline/world.py`, `api/compose.py`, `pipeline/production.py`, whose registry is now built once into a local). `S/api/serve.py`
  is UNEDITED (the reopen and the decisions ride `story_v3` / `v3_decision`, already threaded there).

**Red** — the FINAL test files on a pristine `git archive` export of `f46c90c` (HEAD; `microdrama.__file__` proven to load from the
export; scratch commit `wip/b5-p8-red` = `e64a462`). The base has NO entry point for the gate, so each red is the real service's
answer — a wrong outcome, never an import error:
- `red-p8-a3` — **18 failed** (`test_v3_story_lock_decisions.py`, the refused and replayed decisions):
  `NotAvailable: no handler is composed for the STORY_LOCK gate` on every case that reaches the decision (`fault_point×3`,
  `stale_decision×3`, `untargeted`, `tier_note×4`, `duplicate_note_keys`, `extension_scoped`, `foreign_owner`, `cast_lock`), and the
  `Approved` fixture's own line for the three that need an approved scope (`replayed_approve`, `second_approve`,
  `reused_key`): `AssertionError: the STORY LOCK gate was not decidable when the scope was approved | assert None is not None`.
- `red-p8-b3` — **8 failed** (the rest): `refused_attach`, `count_vs_binding`, `concurrent_approves`, `open_critical×3`,
  `reject_records` — the same `NotAvailable: no handler is composed for the STORY LOCK gate`.
- `red-p8-c2` — **3 failed** (`test_v3_reopen_gate.py -k story_lock`):
  `NotAvailable: reopen_v3_gate ships for the LOCK gate (SEASON_CONCEPT); the STORY LOCK gate becomes decidable with B5's handler`
  on the lifecycle-guards case, `no handler is composed for the STORY_LOCK gate` on the foreign-owner case.

**Green (the worktree, the final tree).**
- `X/integration/v3/test_v3_story_lock_decisions.py` — **26 tests** (`p8-j3`, the whole file on the final tree; the earlier passes
  `p8-g1`–`g5`, `p8-h1`–`h2`, `p8-i1`–`i2`, `p8-j1`–`j2`):
  - **Approve** — `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction`: all N episode rows +
    `episode_tracks` + the child `budget_accounts` under the SEASON_SETUP parent + one binding row per episode in ONE
    transaction; `PLANNED → STORY_LOCKED`; `revision` +1 and `content_revision` +1 exactly; the episodes carry the activation's
    `binding_sha256`; the binding rows' two fences (`content_revision` 0, `story_lock_scope_revision` = r); the approved packs
    byte-unchanged; every new episode read as a `v3` view through the compatibility reader INSIDE the same transaction (PB-10); the
    provenance row naming the exact document triple and `binding_sha256`, and `resolve_approved_story_lock` answering the same
    document (B5R2-4); `created["count"] == N == scope.proposal.episode_count` (the LOCK authority's) and
    `created["binding_count"] == N == len(bound packs)` — two independently derived values — with neither cap in the call.
  - **S1** — `test_each_fault_point_rolls_back_everything[episodes|attach|bindings]`: after each, the counts of `episodes`,
    `episode_tracks`, child `budget_accounts`, `v3_episode_story_bindings` and `jobs` are unchanged, the approvals
    (`approval_events`, `season_revision_notes`), the activation events and the provenance table are unchanged, the activation is
    OPEN and both revisions are unchanged. `test_a_refused_attach_rolls_the_decision_back`: a REAL open reservation on the setup
    account above the envelope → the attach refuses by name and the whole decision rolls back.
    `test_a_count_vs_binding_mismatch_is_refused_through_the_decision_service`: a pack re-sealed as episode N+1 through the
    store — refused by name with nothing written (see Deviations for which line refuses).
  - **S2** — `test_a_replayed_approve_writes_nothing`, `test_a_reused_key_with_other_parameters_conflicts`
    (`IdempotencyConflict`), `test_a_second_approve_is_refused` (`GateNotReady`), `test_two_concurrent_approves_record_exactly_one`.
  - **S4** — `test_a_stale_decision_is_refused[revision|content_revision|binding]` → `StaleRevision`, nothing written, the
    activation open.
  - **S3** — `test_an_open_critical_disables_approve_only[llm|preview|promoted_speaker]`: the blockers named for an LLM CRITICAL,
    an over-cap impact preview and a CRITICAL first reported by finalization's post-promotion re-validation (B-T8 e); Reject
    succeeds on the same activation.
  - **Every note carries a target** — `test_a_revise_with_an_untargeted_note_is_refused_whole`;
    `test_a_tier_note_body_is_the_requested_tier[blank|unknown|conflicting|mixed]` (each refused whole, nothing committed);
    `test_duplicate_note_keys_are_refused_before_anything_commits` (L25 d — B4's P0.5 subclass covers `STORY_LOCK` as built).
  - **S5** — `test_a_foreign_owner_is_answered_not_found` (Approve and Revise).
  - **The extension scope** — `test_an_extension_scoped_activation_is_refused_before_any_write`: no decision, episode, binding
    row or job. **`CAST_LOCK`** — `test_cast_lock_answers_not_available_and_no_cast_activation_opens`.
  - **Reject** — `test_reject_records_no_authority_and_leaves_the_scope_reenterable`: `PLANNED`, no episode row, one
    `track.advanced`, the season not cancelled, the activation closed.
- `X/integration/v3/test_v3_reopen_gate.py` — **14 tests** (11 existing + 3 new; `p8-j2`):
  `test_reopen_at_story_lock_opens_a_fresh_activation_over_the_recomputed_binding` (`202 REOPENED`, every prior decision
  preserved), `test_reopen_at_story_lock_runs_its_lifecycle_guards` (`NOT_AVAILABLE` in a composition without the handler; not
  rejected as its LATEST decision; a stale `expected_revision`; a live member of each of the four kinds; already open),
  `test_reopen_at_story_lock_refuses_a_foreign_owner_before_any_track_lock` (S5 — a `404`, no track lock; the same owner succeeds).
- **The re-run list:** `test_story_lock_attach.py test_decision.py test_v3_lock_decisions.py` — **38 passed** (`p8-rerun-a`);
  `test_gate_rules.py test_commands.py test_episode_story_reader.py` — **67 passed** (`p8-rerun-b`); `test_budget_hierarchy.py
  test_cost_ledger.py test_b2_end_to_end.py` — **38 passed** (`p8-rerun-c`); `test_b3_end_to_end.py test_b4_end_to_end.py` —
  **27 passed** (`p8-rerun-d`); `tests/unit/api tests/unit/pipeline` — **194 passed** (`p8-rerun-e`);
  `test_handler_availability.py` — 6 passed (`p8-j2`). A1's, A2's, B2's, B3's and B4's files are green with their listed rows only.
- **The lock tracer (B-T6 m):** `test_lock_order.py -k "b5_story_lock or existing_episode_track_locked_after"` — 3 passed
  (`p8-j4`): `test_b5_story_lock_approve_chain_conforms_with_no_lo1_or_lo5_event` (W3: the Approve's own-row `episode_tracks`
  inserts after rank 4), `test_b5_story_lock_reopen_chain_conforms_with_no_lo1_or_lo5_event`, and the negative control
  `test_an_existing_episode_track_locked_after_the_season_row_is_an_lo1_inversion`.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all eleven red on the final tree:

| # | The guard reverted | The test that went red |
|---|---|---|
| m1 | the CRITICAL blocker (`if blockers:` → `if False:`) | `open_critical and llm` |
| m2 | the extension refusal in `binding()` | `extension_scoped` |
| m3 | the callback's own `1..N` check | `count_vs_binding` |
| m4 | the untargeted-note refusal | `untargeted` |
| m5 | the provenance row not written | `creates_the_episodes` — `Conflict: the STORY LOCK Approve has no lock-approval provenance row` |
| m6 | conflicting tier notes no longer refused | `tier_note and conflicting` |
| m7 | reopen's live-regeneration guard names no job kind | `test_v3_reopen_gate.py -k lifecycle_guards` |
| m8 | an unknown tier value no longer refused | `tier_note and unknown` |
| m9 | the owner probe no longer checks ownership (S5) | `test_v3_reopen_gate.py -k foreign_owner` |
| m10 | A1's `content_revision` comparison off (S4) | `stale_decision and content_revision` |
| m11 | A1's `revision` comparison off (S4) | `stale_decision` — the `revision` param |

*(the sixth chain's lines: `p8-j4` — 3 passed; `2 failed (B5's case and B2's own foreign-owner case)`; `1 failed`; `1 failed`.)*

**Shared test files (listed rows):**
- `test_handler_availability.py` — `GATES` lost `STORY_LOCK` (handled now); the HTML-form case uses `CAST_LOCK`; the test still
  proves every unhandled gate answers `NOT_AVAILABLE`.
- `test_v3_reopen_gate.py` — `test_reopen_refuses_a_gate_whose_phase_has_not_shipped`: its `STORY_LOCK` case moved to `CAST_LOCK`;
  the three STORY LOCK cases added beside it. No deletion, skip or weakened assertion.
- `test_lock_order.py` — the two B5 chains and the negative control appended.
- `b5_support.py` — P8's helpers (`approve_setup`, `reserve_setup`, `finish_the_promotion`, `lockable_scope`,
  `require_decidable`, `open_activation`, `decision`, `lock_snapshot`, `fault_decision_service`).

**Deviations (recorded):**
- **The count-vs-binding mismatch is refused by `binding()` first.** Through the real decision service the handler's
  `binding()` — recomputed from current content — refuses the pack set that is not `1..N` by name
  (`GATE_NOT_READY`, "… episodes 1..N …") before anything is recorded; the callback's own line is the second behind it and is
  exercised directly on a binding the resolver computed (monkeypatching the read of the pack set for that one call). The brief's
  default expected the callback's own check; the outcome it asks for (no approval, no episode, no binding row, no job, the
  activation OPEN) is the same.
- **S2's Revise replay and S3's Revise success are not in this package** (above): a Revise can succeed only once its round members
  exist. They are P10's cases, extending this file's.

**Hand-off seam points from P8** (the next packages build on these):
- `story_lock.StoryLockHandler(tracks, jobs, store, clock=, fault=)`; `binding()`, `conditions()`, `on_decision()`, `_approve()`,
  `_revise()`; `parse_revise(command, scope, inputs) -> ReviseRequest(episodes, sections, seam, tiers, notes)` with
  `.regenerates`; `unit_index(scope, inputs)`; `episode_unit_id` / `section_unit_id` / `seam_unit_id` / `tier_unit_id`;
  `APPROVE_FAULTS` (the probes: `attach`, `bindings`, `provenance`; `fault="cd7"` is P9's); `TIER_VALUES`.
- `commands.STORY_LOCK_ROUND_JOB_TYPES`; `_reopen_action`'s `reenters_at`.
- Test tools: `support.lockable_scope(world, db, idea=)` (a scope at `PLANNED` with an open activation and the setup budget
  approved), `support.require_decidable(db, world, scope)`, `support.open_activation(db, season_id)`,
  `support.decision(db, season_id, action, key=, **extra)`, `support.lock_snapshot(db, season_id)`,
  `support.fault_decision_service(world, db, fault=)`.

## P9 — the CD7 seam behind the lock-APPROVE decision context (OR-1 A)

**As built** (the ruling's one authorized edit to A1/A3 seam code; the note's pins are `[b5-33]`–`[b5-34]`):
- **`S/core/jobs.py`** — `LockApproval` (a frozen dataclass: the scope, its content revision on the locked row, the
  activation, the approval event) and one additive, default-off keyword on `JobService.enqueue`,
  `lock_approval=None`. With the context of the SAME scope and `expected_content_revision == context.content_revision +
  1`, the fence runs at the context's revision — the scope's current one, which keeps the ancestor SHARE and the
  cancellation check — after `_prove_lock_approval` proves the context against the rows THIS transaction wrote (the
  approval row, its `DECIDED` activation event, an `APPROVE` on a gate of `LOCK_FENCE_GATES`, for that scope). Every
  other `+1` is refused exactly as before: "the fence value is from the future".
- **`S/core/v3_gates.py`** — `GateBinding.lock_approval` (default `None`), set only by A1's decision at its step 8, for
  an `APPROVE` on a `LOCK_FENCE_GATES` gate; the handler callback receives it through the binding it already takes.
- **`S/story_v3/story_lock.py`** — `_enqueue_casting`, the last step of the Approve callback after the provenance row:
  ONE `jobs.enqueue` of `cast_v3.enter_casting`, only while `JOB_SPECS_BY_TYPE` registers the type — the payload
  validated by the REGISTERED spec's own input model over `{season_id, track: "planning", expected_content_revision}`,
  `logical_work_id = enter-casting:<scope>`, the semantic key `enter-casting:<scope>:<content_revision>` (the key and
  the fence carry the post-Approve revision), `causation_id` = the approval event, fenced through the decision's own
  context. Without C's registration nothing is enqueued. A callback outside A1's decision transaction fails by name
  (`Conflict`), never silently. The probe `fault="cd7"` is the fourth crash point.

**Red** — the FINAL test files on a pristine `git archive` export of `7dfb315` (HEAD; `microdrama.__file__` proven to
load from the export; scratch commit `wip/b5-p9-red` = `a3f67d8`):
- `red-p9-b` — **5 failed** (`test_v3_story_lock_decisions.py -k "cd7 or fence_one_ahead or without_the_registered_type"`):
  `test_each_fault_point_rolls_back_everything[cd7]` — `Failed: DID NOT RAISE FaultInjected` (the decision committed);
  `test_the_cd7_job_carries_its_work_id` — `AssertionError: the Approve did not enqueue phase C's casting continuation |
  assert 0 == 1`; `test_the_cd7_job_is_fenced_at_the_post_approve_revision_and_reaches_its_handler` — the same
  assertion; `test_a_fence_one_ahead_needs_this_decisions_own_context` — `AssertionError: A1's decision handed its
  Approve callback no lock-approval context | assert None is not None`. The fifth line,
  `test_without_the_registered_type_no_casting_job_is_enqueued`, is the CONTROL (it passes on the base by design) and
  failed there only on a test-authoring fault of the first run (a `%` in a literal `LIKE` pattern, which psycopg reads
  as a placeholder); fixed before the implementation and green since.
- `red-p9-a` — **1 failed** (`test_lock_order.py -k "b5_story_lock_approve_chain"`): the chain's new line —
  `ValueError: not enough values to unpack (expected 1, got 0)`: no casting job on the base.

**Green (the worktree, the final tree).**
- `X/integration/v3/test_v3_story_lock_decisions.py` — **31 tests** (`p9-g3`, the whole file): P8's 26 and
  - `test_the_cd7_job_carries_its_work_id` (L21): one job, `logical_work_id = enter-casting:<scope>`, the planning
    track, caused by the approval event;
  - `test_the_cd7_job_is_fenced_at_the_post_approve_revision_and_reaches_its_handler` (B-T9 f): exactly one job after
    the Approve, its `expected_content_revision` = the scope's new `content_revision` and its semantic key carrying the
    same value; through normal worker admission — the composed runtime over `v3_job_types={CD7}` — the claim admits it
    (never a stale cancellation), the stub handler runs with that fence, the job `SUCCEEDED`, no second job;
  - `test_a_fence_one_ahead_needs_this_decisions_own_context` (the ruling's required refusals): inside the live decision,
    from its own callback — `+1` WITHOUT the context → "from the future"; this decision's context naming a fence more
    than one ahead → "from the future"; a context that is no decision of this transaction → refused by name; beside it,
    in its own transaction — ANOTHER scope's context (two scopes at the same content revision, so only the scope check
    separates it) → "from the future", nothing enqueued for the other scope; after the commit the decision's own
    context is spent (the fence refuses it as stale);
  - `test_each_fault_point_rolls_back_everything[episodes|attach|bindings|cd7]` — the fourth crash point after the
    CD7 enqueue: the B-T9 counts and both revisions unchanged, the approvals, the activation events and the provenance
    table unchanged, the activation OPEN, and **no casting job survived the rollback** (the stub is registered at every
    point, so a job could have existed);
  - `test_without_the_registered_type_no_casting_job_is_enqueued` — the control: no `cast_v3.*` job after an Approve
    in a composition that registers none.
- `X/integration/v3/test_lock_order.py -k "b5_story_lock"` — **2 passed** (`p9-g2`): the Approve chain now carries
  `#5` the CD7 INSERT and its fence (SHARE, re-entrant on the `#2a` row) with no LO-1/LO-5 event, and exactly one
  casting job comes out of it (B-T6 m).
- **A1's and A3's suites, UNEDITED:** `tests/unit/core tests/unit/workers` — **511 passed** (`p9-rerun-a`);
  `test_fence.py` — **46 passed** (`p9-rerun-b`); `test_decision.py test_gate_rules.py test_story_lock_attach.py
  test_v3_lock_decisions.py test_commands.py` — **93 passed** (`p9-rerun-c`); `test_handler_availability.py
  test_v3_reopen_gate.py` — **20 passed** (`p9-rerun-d`); **`make v3-pilot` — `8 stages, 0 failed`** (the pilot
  composes its own test handler for STORY LOCK and takes the context through unchanged). `make lint` — "All checks
  passed!" / "800 files already formatted"; `make contracts-check` — `146 schemas, 118 valid and 190 invalid
  examples; OK`.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all four red:

| # | The guard reverted | The test that went red |
|---|---|---|
| m1 | `_prove_lock_approval` not called | `fence_one_ahead` — `DID NOT RAISE Conflict` (the forged context admitted) |
| m2 | the same-scope check off | `fence_one_ahead` — `DID NOT RAISE Conflict` (another scope's context admitted) |
| m3 | A1's decision hands its callback no context | `fence_one_ahead`, `cd7_job_is_fenced…` and `fault_point[cd7]` — 3 failed (`the casting continuation needs the lock approval's decision context`) |
| m4 | "exactly one ahead" no longer required | `fence_one_ahead` — `DID NOT RAISE Conflict` (a fence two ahead admitted) |

**Test-authoring faults of the first green run (fixed before the commit; none a product fault):** the context case
probed ANOTHER scope's context from inside the live decision — and the lock tracer refused it, rightly: enqueueing
another scope's tracked work inside a decision takes that scope's track lock after this scope's season row, an LO-1
inversion (`LockOrderViolation … v3_tracks._lock_fence_rows <- v3_tracks.fence <- jobs.JobService.enqueue`). The probe
now runs in its own transaction beside the decision (the refusal it proves is the same, and m2 stays red).

**Shared-registry edits (the ruling's authorized seam rows; nothing else in `S/core/`):**
- `S/core/jobs.py` — `LockApproval`, `_prove_lock_approval`, the `lock_approval` keyword and its branch in `enqueue`.
- `S/core/v3_gates.py` — `GateBinding.lock_approval`; the `replace(...)` at step 8.
- `S/story_v3/story_lock.py` — `CD7_JOB_TYPE`, `APPROVE_FAULTS` gains `"cd7"`, `_enqueue_casting`, its call.
- `X/integration/v3/b5_support.py` — `CD7`, `CastingStepInput`, `register_casting_stub`; `test_lock_order.py` — the
  Approve chain registers the stub and asserts the job.

**Hand-off seam points for C** (the CD7 call site and its status):
- `S/story_v3/story_lock.py::_enqueue_casting` (called last in `StoryLockHandler._approve`): the job is enqueued when
  — and only when — `JOB_SPECS_BY_TYPE["cast_v3.enter_casting"]` exists. **C's contract with B5:** the registered
  spec's `input_model` must validate `{season_id, track: "planning", expected_content_revision}` (the scoped V3 base
  `V3ScopedStepInput` satisfies it); the job's queue is the spec's; it arrives fenced at the post-Approve
  `content_revision` (current at C's first claim, provided C declares the type in the runtime's `v3_job_types`);
  `logical_work_id = enter-casting:<scope>`; `causation_id` = the STORY LOCK approval event; one job per Approve per
  scope revision (the semantic key). Without C nothing is enqueued and C's own route is the trigger.
- OR-1 is RULED A and built: nothing of P9 waits.

**Deviations (recorded):** none. `causation_id` of the CD7 job is the approval event (the brief names the key, the
work id and the fence; the cause is B5's choice, recorded here and in the note).

## P10 — tier revalidation: `apply_tier_update`, the `TIER`-targeted Revise, the mixed round

**As built.** The note's pins are `[b5-35]`–`[b5-39]`. OB-13: no standalone `edit_tier` exists; the
`TIER`-targeted STORY LOCK Revise is the shared internal operation's one pilot entry.
- **`S/story_v3/tiers.py`** — `apply_tier_update(tx, store=, scope, character_key, tier, bible, packs, seam,
  episode_count, profiles, keys, now)` → `TierUpdate(document, version_written, bible, profiles, tiers)`; refusals are
  `TierUpdateRefused(message, **details)`, all BEFORE the one write: the key identifies exactly one cast member; an
  unpromoted extras role has no tier to edit; the asked tier is not the current one; **a demotion to `EXTRA` is the
  promotion validation re-run** (N22 — a speaker keeps its voice demand, a role framed `RECOGNISABLE` in two scenes keeps
  its identity coverage, a role in two episodes is at least `SUPPORTING`); the deterministic bible rules pass over the
  updated bible (`BIBLE_TIER_EXTRA`); the demand derivation holds under the updated tiers with no voice or identity demand
  dropped; the season critic's deterministic checks report no CRITICAL the update introduced. The override persists as a
  NEW VERSION of the document that carries the key's tier — the bible for an embedded character, the standalone
  `CharacterProfile` for a promoted role — and nothing else.
- **`S/story_v3/revise_round.py`** (new) — the Revise round's producers: `live_member` (the lifecycle guard),
  `revision_notes` / `episode_note_lines` (OR-5 A), `RoundFacts` / `round_facts` (the generation round, the intake
  reference by B2's formula), `plan_template`, `enqueue_first_member` (B4's own `_enqueue_member`),
  `enqueue_round_critic` (the join's terminal enqueue, for a tier-only round).
- **`S/story_v3/story_lock.py::_revise`** — the fail-closed `NOT_AVAILABLE` line is gone: (1) `parse_revise`; (2) the
  lifecycle guard; (3) the TIERS synchronously, a refusal re-raised as `SchemaInvalid` so the whole decision rolls back;
  (4) the decision enqueues ONLY the round's first member, `causation_id` = the approval event — the lowest noted pack; a
  tier-only Revise enqueues the `human-revise` critic itself. (The scoped bible member is P11's.)
- **Listed rows in B4's files:** `episode_join.py` — `_enqueue_member` propagates the revision carrier;
  `_enqueue_season_critic`'s body moved into `_critic_job`, and `enqueue_critic_round` exposes it to the decision
  transaction (B4's function, name and signature unchanged). `plan_episode.py` — the notes for the job's own episode ride
  the architect prompt's previous-findings block. `episode_assembly.py` — **`seam_for_bible_version` learns the
  tier-only bible version** (below). `S/contracts/v3_story.py` — `PlanEpisodeStepInput.revision_approval_event_id`.
- **Found by P10's own mixed-round case and fixed before the commit:** a re-plan pinned at a tier-only bible version
  failed by name in B4's read phase — `no bible completion wrote bible version 2; the seam is never read as current`.
  B4's resolver looks for the bible COMPLETION that wrote the pinned version; a tier-only version is written by the
  decision, not by a completion. The resolver now lets a version the scope's job rows record as a tier-only write (the
  same carrier pair P7's producing-round resolver reads) inherit the seam of the version it derives from, recursively
  down to the completion below; a version nothing wrote and nothing recorded is refused as before (B4's own refusal
  tests are green). Without it every mixed embedded-tier Revise stalled the gate.

**Red** — the FINAL test files on a pristine `git archive` export of `a0c8934` (HEAD; `microdrama.__file__` proven to
load from the export; scratch commit `wip/b5-p10-red` = `ea05a78`):
- `red-p10-b1` — **3 failed**: `test_a_tier_only_revise_…`, `test_a_promoted_roles_tier_update_…`,
  `test_a_demotion_that_drops_neither_…` — `NotAvailable: a STORY LOCK Revise's regeneration is not composed in this
  build; nothing was recorded` (the base's fail-closed answer to a valid Revise).
- `red-p10-b2` — **3 failed**: `test_the_mixed_tier_plus_pack_round_…`, `test_with_an_open_critical_…`,
  `test_two_notes_on_one_episode_replan_once` — the same `NotAvailable`.
- `red-p10-a2` — **7 failed** (the shared-scope batch, on the final files): the three
  `test_a_demotion_to_extra_is_refused_…`, `test_an_unpromoted_extras_role_is_refused` and
  `test_a_mixed_embedded_tier_and_episode_revise_…` — the same `NotAvailable`; the two operation-level cases
  (`…both_a_character_and_an_extras_role…`, `…refused_by_the_bible_rules`) — `AssertionError: the shared internal
  tier-update operation does not exist on this base` (the base has NO entry point for a tier update at all).
- *(The first run of that batch, `red-p10-a`, showed 5 failed and 2 errors: the errors were a test-helper fault — a
  `b3.rows` call passed one tuple instead of varargs — fixed before any green run; `a2` is the proof on the final files.)*

**Green (the worktree, the final tree).** `X/integration/v3/test_v3_tier_revalidation.py` — **13 tests** (`p10-g6` 5,
`p10-g7` 5, `p10-g8` 3):
- **The tier-only Revise** (`test_a_tier_only_revise_applies_its_update_in_the_decision_transaction`) — B-T10 c, d: the
  update lands synchronously (a new bible version with ONLY that tier changed); the transaction has no fence bump, no
  supersede and no successor open (`content_revision` unchanged, the activation count unchanged, no `gate.superseded`,
  one `DECIDED` event); exactly one `story_v3.season_critic` job, `human-revise`, caused by the approval event, carrying
  the tier-only version and its predecessor's producing round; **S2** — the same command replayed returns the stored
  response and writes nothing; after the round a NEW activation is open, both documents at their next versions, the
  binding's tier table and the demand counts carry the new tier, every pack keeps its exact identity triple, and the
  successor activation is decidable (an Approve records `STORY_LOCKED`).
- **A promoted role's update** writes its `CharacterProfile` (v+1) and never the bible; no provenance is recorded.
- **The refused demotions** `[ally|lead|market-crowd → EXTRA]` — B-T10 e: refused by name with the reasons, and the
  whole decision rolls back (no approval, no note, no new document version, no job, the activation open, the gate's
  rows unchanged). **The control** (the lead `PRINCIPAL → SUPPORTING`) is recorded, and after the round the lead keeps
  its identity coverage and every voice and identity demand id is byte-identical (B-T8 b).
- **An unpromoted extras role** is refused through the route (a scope whose bible holds a second role no episode shows).
- **The operation itself:** an embedded character demoted to `EXTRA` is refused by the bible rules (`BIBLE_TIER_EXTRA`);
  a key that is both a character's and an extras role's is refused before any critic pass or write.
- **The mixed tier-plus-pack round** (B5R2-5): the tier lands in the decision; the decision enqueues ONLY the plan member
  (round 2, `human-revise`, the noted episode, the revision carrier, the new bible version and its provenance) and NO
  critic; the critic starts at that member's completion; no other episode re-plans; the demand list and the binding
  carry the new tier.
- **The mixed embedded-tier round that makes a role eligible** (B-T8 c): the re-planned pack shows the unpromoted role
  `RECOGNISABLE` in two scenes; the critic's promotion caller resolves the tier-only bible version's producing round
  through the recorded association — exactly one promotion, SUCCEEDED, at the inherited round, and STORY LOCK reopens;
  no named error, no stalled gate.
- **S3's Revise half** — with an open CRITICAL, Approve is refused with the blockers named and a Revise naming that
  episode is recorded on the same activation. **L25 (d)** — two notes on one episode: one regeneration.
- **The re-run list:** `test_v3_demand_list.py test_v3_tiers.py test_story_v3_promote_profile.py test_v3_episode_join.py`
  — **103 passed** (`p10-rerun-a`); `test_story_v3_plan_episode.py test_v3_episode_prompts.py
  test_v3_lock_decisions.py test_b4_end_to_end.py` — **86 passed** (`p10-rerun-b`); B2's, B3's and B4's files unedited.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all five red:

| # | The guard reverted | The test that went red |
|---|---|---|
| m1 | the demotion guard off (`if tier == EXTRA:` → `if False:`) | `demotion_to_extra and market-crowd` |
| m2 | the deterministic bible rules not re-run | `bible_rules` |
| m3 | the unpromoted-role refusal off | `unpromoted` |
| m4 | the ambiguous-key refusal off | `both_a_character` |
| m5 | the tier-only seam inheritance off (B4's resolver) | `mixed_tier_plus` |

*(the third chain's lines: `mut-p10-demotion-guard-off` — `Failed: DID NOT RAISE SchemaInvalid`;
`mut-p10-bible-rules-off` — `DID NOT RAISE TierUpdateRefused`; `mut-p10-unpromoted-off` — `KeyError: 'neighbours-2'` (with
the guard off the operation reached the profile lookup of a role that has none — the guard is what makes it a named
refusal); `mut-p10-ambiguous-key-off` — `KeyError: 'declarations'` (with the first line off, the deterministic bible rules
still refuse the collision — `BIBLE_CAST_KEY_COLLISION` — a second line, which the test's pinned first refusal shows);
`mut-p10-seam-fallback-off` — the plan member `FAILED … no bible completion wrote bible version 2`.)*

**Deviations (recorded):**
- **Two cases are proved on the operation, not through the route:** the ambiguous-key case (a scope whose bible carried a
  key both as a character and as an extras role cannot reach an open activation through the real surfaces — the bible
  critic refuses the collision first) and the `BIBLE_TIER_EXTRA` case (every character of the canonical scope speaks, so
  the promotion guard fires first through the route; the case passes no pack to show the rule that refuses).
- **S2's Revise replay** is asserted inside `test_a_tier_only_revise_…` (the same command replayed), not as a separate
  node in P8's file; **S3's Revise success** is `test_with_an_open_critical_a_revise_succeeds_where_approve_is_refused`
  in this file (the brief names it beside P8's `test_an_open_critical_disables_approve_only`).
- **`S/story_v3/episode_assembly.py` is edited** — not among the brief's listed rows for B4's files and not in its
  expected-untouched set: `seam_for_bible_version`'s tier-only fallback, with the reason above.

**Hand-off seam points from P10** (the next packages build on these):
- `tiers.apply_tier_update`, `tiers.TierUpdate`, `tiers.TierUpdateRefused`; `revise_round.live_member`,
  `revise_round.revision_notes`, `revise_round.episode_note_lines`, `revise_round.RoundFacts` / `round_facts`,
 `revise_round.plan_template`, `revise_round.enqueue_first_member`, `revise_round.enqueue_round_critic`,
 `revise_round.REVISE_ORIGIN` / `ROUND_JOB_TYPES` / `LIVE_STATUSES`; `episode_join.enqueue_critic_round`,
 `episode_join._critic_job`; `PlanEpisodeStepInput.revision_approval_event_id`.
- Test tools: `support.note` / `episode_unit` / `tier_unit` / `section_unit` / `seam_unit` / `tier_note`,
  `support.revise`, `support.known_jobs` / `jobs_since`, `support.run_revise_round(…, closed=, known=, runtime=,
  ignore=)`, `support.bible_of` / `profile_of` / `current_documents` / `pack_triples` / `document_versions` /
  `gate_facts` / `tier_of`, `support.two_role_scope(…, script_second_role=False)`,
  `support.lockable_scope(…, two_roles=True)`.

**Findings (recorded, not fixed):** none new beyond the cards' classes.

## P11 — the Revise-round chain: noted packs, the scoped `story_v3.bible` round, the seam

**As built.** The note's pins are `[b5-40]`–`[b5-43]`. OR-3 A (the registered `story_v3.bible_revision` v1, in place since P2)
and OR-5 A.
- **The noted-pack round** needs no new join: the decision enqueues the first member (P10) and B4's ONE join
  (`episode_join.continue_round`, its carried branch, untouched) carries the rest and the terminal `human-revise` critic.
- **The scoped `story_v3.bible` round** — `S/story_v3/bible_revision.py` (new) and the listed rows in B3's `bible.py`:
  - `BibleStepInput` gains `revision_prompt_ref` (the scoped call's own pin — the OB-3 oracle's mapping; B3's two pins stay
    B3's and a scoped job carries all three), `revision_approval_event_id` and B4's pair; the model refuses a job that carries
    one without the others;
  - `resolve_bible_prompts` answers B3's two pins as before and, with the carrier, the third;
  - the handler's scoped branch: the read phase (the CURRENT bible and seam; the notes naming a section or the seam), the
    revision call (`story-v3-bible-revision:<scope>:r<round>:g<gen>:a<attempt>` over the revision prompt's own frozen schema, with
    B3's profile, model, budget and deadline), the merge (returned sections only for noted sections, each once, non-empty, every
    noted section returned; everything else byte-identical; a targeted seam's threads keep the status the current seam stands
    with — the status is DERIVED, never the model's), B3's attempt ladder and B3's two critics unchanged (the LLM one over the
    MERGED candidate's wire — a pure function of the stored output and the current records);
  - `complete_bible`'s scoped branch: both documents written as B3's bundle, no advance, and the join —
    `revise_round.after_scoped_bible`: the first noted pack through B4's own producer, else the terminal critic. A job without
    the carrier keeps B3's behaviour exactly.
- **`S/story_v3/story_lock.py::_revise`** — a note naming a bible section or the seam now enqueues the scoped job as the round's
  first member (the last fail-closed `NOT_AVAILABLE` line of the Revise callback is gone).
- **The bundle rule** (`[b5-42]`): a scoped completion re-seals BOTH documents — for a seam-only Revise the bible gains a version
  whose content is byte-identical — so every bible version a job wrote is named by exactly one completion with exactly one seam
  version, and B4's `seam_for_bible_version` and P7's `bible_producing_round` answer by their first rule.

**Red** — the FINAL test files on pristine exports (`microdrama.__file__` proven to load from each export; the worktree's WHOLE
test tree over it, because the file imports P10's test module and helpers; scratch commit `wip/b5-p11-red`):
- **The noted-pack cases against `a0c8934`** (the P9 commit — the base before P10's chain, which is where their behaviour landed;
  ``red-p11-pack-a3` — **4 failed, 12 deselected**: `test_a_revise_on_episode_k_regenerates_only_k` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded; `test_the_note_reaches_only_its_episodes_prompt` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded; `test_demand_ids_are_stable_across_an_episode_revise` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded; `test_a_cancelled_member_blocks_the_chain_and_has_no_retry` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded; `red-p11-pack-b3` — **3 failed, 13 deselected**: `test_a_failed_member_blocks_the_chain_and_its_retry_resumes_it` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded`).
- **The scoped cases against `c38ea15`** (the P10 commit: a section or seam Revise answered `NotAvailable` there;
  ``red-p11-scoped-a3` — **5 failed, 11 deselected**: `test_a_completed_scoped_bible_job_is_never_finished_twice` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_one_bible_section_revise_regenerates_only_the_noted_section` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_one_seam_revise_replaces_the_seam_and_keeps_the_bible_content` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_a_sections_and_packs_round_runs_the_bible_member_first` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_an_invalid_revision_output_is_a_new_attempt` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `red-p11-scoped-b3` — **4 failed, 12 deselected**: `test_the_revision_call_parks_on_a_quota_or_provider_refusal[quota]` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_the_revision_call_parks_on_a_quota_or_provider_refusal[provider]` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded; `test_a_stale_scoped_bible_result_writes_nothing_and_continues_nothing` — microdrama.contracts.errors.NotAvailable: a STORY LOCK Revise of a bible section or the seam is not composed in this build; nothing was recorded`).

**Green (the worktree, the final tree).** `X/integration/v3/test_v3_revise_round.py` — **16 tests**
(`p11-j1` 4 passed, 11 deselected, `p11-j2` 3 passed, 12 deselected, `p11-j3` 4 passed, 11 deselected, `p11-j4` 4 passed, 11 deselected):
- **Only *k* regenerates** (B-T10 a): one `plan_episode(k)` at its next planning round, the round's carrier and the revision
  carrier on it, no job for any other episode, every other pack's version unchanged, one `human-revise` critic caused by that
  member, nothing invalidated (a non-invalidated later pack survives — C-M18).
- **The note reaches only its episode's prompt** (OR-5 A / L15): each note's body is a `> ` value line of ITS episode's frozen
  architect request and of no other's; an episode no note named carries neither.
- **Demand IDs are stable** (B-T8 b): after an episode Revise through the decision route every item both lists hold carries the
  same id; the characters', voices' and locations' ids are identical sets.
- **The invalid dependent** (B-T10 b): episode 3 re-planned with every beat id changed (a scripted architect output) → the
  critic reports episode 4 as a CRITICAL `continuity-dependent` — and the §6.1 re-check's `episode_recap_unknown_beat` for the
  same stale recap — without regenerating it; the gate re-opens with the CRITICAL; Approve is refused with the blockers named;
  a second Revise on episode 4 ("Revise these too") clears the report and Approve succeeds.
- **Adjacent noted episodes** (phase-B §16; B-T6 i): only the first member at the decision, exactly one next at its completion,
  exactly one critic at the last; episode 6's new recap names episode 5's NEW beats.
- **A failed member blocks the chain and its Retry resumes it** (B-T6 k): three refused architect attempts → `FAILED
  `EPISODE_INVALID``; `BLOCKED (failed)` through `planning_waits`; nothing behind it; `retry_failed` → B4's replacement (a fresh
  generation identity; the same round, cause, carrier and authorized set) → the chain completes; every re-plan of the round is
  the human's.
- **A cancelled member blocks the chain and has no Retry** (`InvalidTransition`); it projects no wait (the cards' class).
- **One bible-section Revise** (B-T10 c): one scoped job at round 2 with three pins; the noted body replaced by what the revision
  call returned; every other section and field byte-identical; both documents written as the bundle; one critic ends the round;
  the call is the revision prompt's (`[call: story_v3.bible_revision]`), and B3's generation call for that round was never made.
- **One seam Revise** (B-T10 c): a SCRIPTED revision output whose threads differ → the new seam version carries them and the
  bible's content is byte-identical.
- **A sections-and-packs round**: the decision enqueues only the bible member; its completion enqueues the pack (reading the
  bible at the version just written, with the revision carrier); that member's completion enqueues the critic.
- **The revision call's clauses** (B-T6 a–e, h on it): an output revising a section no note named is an invalid content attempt —
  attempt 2 is a NEW `logical_call_id` whose prompt carries the refusal (B-T6 b); `QUOTA_5H` → `RETRY_WAIT`, `WAITING_QUOTA` with
  a `run_after` (B-T6 c); a provider-reason refusal → `WAITING_PROVIDER` (B-T6 d); a stale scoped result is refused by the
  completion's fence — nothing written, no continuation (B-T6 e); death at the commit boundary with both results settled →
  nothing lands, and recovery (lease expiry → requeue → a fresh claim) replays the settled outputs with NO second model call and
  writes once (B-T6 a, j, l); the OB-3 oracle runs over every frozen call of the file (autouse, B-T6 h).
- **A completed scoped job is never finished twice** (B-T6 l; `p11-j5b` — 1 passed, 15 deselected): through the composed runtime its LAST action is `COMPLETED_IN_TX` and its only one (the earlier cycles are its waits for the two model calls), the job `SUCCEEDED`, the bible exactly one version further.
- **The re-run list:** `test_v3_bible_critic.py test_v3_bible_prompts.py test_v3_episode_join.py test_v3_episode_prompts.py` — **150 passed** (`p11-rerun-1`); `test_story_v3_bible.py` — **28 passed** (`p11-rerun-2`, B3's file unedited); `test_b3_end_to_end.py` — **13 passed**; `test_story_v3_plan_episode.py` — **42 passed**; `test_story_v3_season_critic.py` — **14 passed, 12 deselected + 12 passed, 14 deselected** (`p11-rerun-5a/5b`); `test_v3_season_join.py` — **14 passed, 9 deselected + 9 passed, 14 deselected** (`p11-rerun-5c/5d`; the two files exceeded one batch's time limit together — `p11-rerun-5` was cut at 22 passed, so they were re-run split by name); `test_v3_tier_revalidation.py` — **13 passed**; `test_v3_story_lock_decisions.py -k "revise or untargeted or tier_note or duplicate_note or cast_lock"` — **7 passed, 24 deselected**. B2's, B3's, B4's and P8/P10's files are green with their listed rows only.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all three red:

| # | The guard reverted | The test that went red |
|---|---|---|
| m1 | the note filter off (a note rides every episode's prompt) | `reaches_only` |
| m2 | a section no note named is accepted | `invalid_revision` |
| m3 | the noted packs never follow the bible member | `sections_and_packs` |

*(m1 — the note reached episode 6's prompt; m2 — the unnamed section was accepted; m3 — the critic was enqueued where the pack member belongs.)*

**Not done in this package (said plainly, for the report's clause maps and the next session):**
- **`test_death_mid_chain_resumes_the_round`** (L10 on the PLAN member's completion, B-T6 j on the Revise join) is NOT written.
  The scoped bible completion's crash case is; the plan member's own is B4's (`test_story_v3_plan_episode.py`) and P7's join
  cases cover the join after a completion.
- **`test_lock_order.py` is not extended** with the scoped-bible completion's and the Revise decision's chains (B-T6 m): the
  scoped completion is B3's `complete_bible` transaction (B3's conformance case) followed by the same enqueue B4's chain makes.
- The scoped-bible job's replacement Retry (a FAILED scoped job retried through B3's bound factory with its carrier intact) is
  not exercised.

**Deviations (recorded):**
- **The revision call's pin is its own field** (`BibleStepInput.revision_prompt_ref`), not `prompt_ref` renamed to the revision
  prompt: the OB-3 oracle P2 committed maps `story-v3-bible-revision:` to `revision_prompt_ref`, and B3's two pins stay valid on
  a scoped job.
- **A seam-only Revise re-versions the bible** (content byte-identical) — the bundle rule above.
- **A targeted seam's threads keep their current status**; B3's generation stamps every thread `OPEN` because no pack exists
  then.
- **The pack cases were red-proven against the P9 export**, not the P10 one: their behaviour landed with P10's chain, which P10's
  mixed round needed (the plan recorded at P10).

**Hand-off seam points from P11:**
- `bible_revision.load_scoped_round` / `revise_candidates` / `revision_call` / `run_scoped_round`;
  `revise_round.next_bible_round` / `enqueue_scoped_bible` / `after_scoped_bible` / `BIBLE_JOB_TYPE`;
  `BibleStepInput.revision_prompt_ref`; `episode_assembly.seam_for_bible_version` (P10's row).
- Test tools: `support.run_revise_round(…, runtime=, ignore=)`; `support.script_architect(…, round_no=, gen=)` with
  `support.renumber_beats`; the frozen request's JSON body carries the prompt under `prompt`.

**Findings (recorded, not fixed):** none new.
## P12 — the Tab 3 read model (for B6)

**As built.** The note's pins are `[b5-44]`–`[b5-52]` (a new §8.1). One typed model OUTSIDE `S/contracts/` —
`S/story_v3/story_lock_view.py` (`StoryLockView :238`, `build_story_lock_view :687`) — behind ONE read route,
`GET /v3/seasons/{season_id}/story-lock` (`S/review/v3_api.py:311`, in `build_v3_story_router`), through
`StoryV3Service.story_lock_view(principal, season_id)` (`S/story_v3/commands.py:241`). Plain reads on a readonly
transaction — no lock, no write, no tracer event. B5 builds no template, script or page: `review/v3_ui.py` and
`review/v3_progress.py` are unedited, and `S/api/serve.py` is unedited (the route rides `story_v3`, threaded at `:83`).
B5 adds exactly one route here and no command surface (the reopen at the second gate was P8's).
- **Where it is served:** wherever `services.story_v3` is — `build_services` and the staging app. The production
  composition composes no `StoryV3Service` (B2's recorded gap), so it serves neither the intake, the reopen nor this
  read route: recorded, not fixed.
- **Two renderings, one shape** (`[b5-45]`): the FULL view when `finalization.current_binding` resolves — the binding
  recomputed from current content, what the handler's own `binding()` answers; otherwise the PARTIAL view: what exists
  (the episodes so far with `version_status`; `binding_units` `[]`, `demands` `null`, `approve_blockers` `[]`), nothing
  invented. Every field is present in both.
- **The fields are the brief's** ("What B6 needs from B5"), each with its pin: `version_status` (`[b5-46]`); the round
  and its blast radius (`[b5-47]`) — one live job is read back up the cause chain (a promotion names the critic that
  planned it, the critic the member that completed last, a member its round's origin), so the critic continuation and
  the promotion that END a repair or Revise round still name it; `state` is `planning` / `repair` / `revise` / `idle`;
  `replanning_now` is the episodes taken on and `deferred` the undecided ceiling while the chain advances; the seam
  threads' DERIVED status (`[b5-48]`, PB-12); `binding_units` built from the handler's own `unit_index` (`[b5-49]`) —
  the one source A1's recorder validates against — each with its episode number, section path, or character key +
  current tier + the three bare tier values; `tiers[]` sorted by key (the binding's order); `approve_blockers`
  mirroring the callback's (a)–(c) and never (d) (`[b5-50]`); `invalid_dependents` / `impact_preview` (`[b5-51]`);
  `handler_available` (`[b5-52]`).

**What session 5's first pass left and session 6 found.** The first pass (16:42–16:58Z) recorded a red on a four-case
file and never wrote its section. Reading its five green failures line by line: three were SOURCE faults — `p12_src.py`'s
anchor had put the route into `build_v3_amendment_router` (A4's router, over A4's service), so the staging app did not
serve it at all; and two `BlastRadiusView(...)` calls passed positional arguments to a pydantic model (`TypeError` on
every non-idle round) — and two were B4's end-to-end route pin, green again unedited once the route is served. Two more
source faults surfaced only when the full view first rendered: the view passed A1's `RevisionNoteTarget` records raw into
its own discriminated union (pydantic refused them — `422` on every scope with an open gate), and the round's members
listed a job twice when it was both the live job and the chain's top. Each was fixed in the source; no assertion was
weakened to get past any of them.

**Red** — the FINAL test files on a pristine export of `ec9449d` (the P11 commit: no route, no read model there;
`microdrama.__file__` proven to load from each export; scratch commit `wip/b5-p12-red` `4385e9b`). **All ten lines are
behavioural** — the route answers `404` on the base:
- `red-p12i-a` — **1 failed, 9 deselected**: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` —
  `AssertionError: assert 404 in (401, 403)` (a session-less GET: the route does not exist).
- `red-p12j-b` — **3 failed, 7 deselected**: `test_with_an_open_critical_the_payload_shows_the_blockers`,
  `test_a_critical_first_reported_by_finalization_is_on_the_view`, `test_the_golden_shape_pins_every_field` — each
  `AssertionError: 404: {"detail":"Not Found"}` / `assert 404 == 200`.
- `red-p12i-c` — **3 failed, 7 deselected**: `test_before_planning_completes_the_payload_shows_the_episodes_so_far`,
  `test_a_seam_thread_shows_its_derived_status_never_its_stored_label`,
  `test_handler_available_is_false_in_a_composition_without_the_handler` — each `assert 404 == 200`.
- `red-p12i-d` — **3 failed, 7 deselected**: `test_during_a_repair_round_the_payload_shows_the_blast_radius`,
  `test_invalid_dependents_name_the_episodes_of_revise_these_too`,
  `test_an_impact_preview_is_on_the_view_and_blocks_approve` — each `assert 404 == 200`.
- `red-p12i-e` — **1 failed, 14 deselected**: `tests/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s`
  — the registered set (53 routes) lacks the read route.
*(An earlier red of the golden case failed on the module's `ImportError`; the case was reordered to read the route
first, and the red above is that final file's.)*

**Green (the final tree).** `X/integration/v3/test_v3_story_lock_view.py` — **10 tests**: `p12i-g1` 1 passed;
`p12j-g2` 3 passed (the final file); `p12i-g3` 3 passed; `p12i-g4` 3 passed. Gates: `make lint` — "All checks passed!"
+ "806 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
examples; OK" (`p12i-lint.log`, `p12i-contracts.log`). Every view in the file is read through the ROUTE as the season's
own owner, then checked: the typed model's dump round-trips exactly (L11), and the payload is walked against `_GOLDEN`.
- **The route** (L1, L11; S5): the owner `200`; a missing season `404`; a stranger `404` — like a missing one; no human
  session `401`/`403`. At the open gate: the activation and the `decision` block equal the activation row's own fields;
  `binding_units` is EXACTLY the handler's targets (24 `episode_plan` with their `v3_story_record_id` ids, every
  `bible_section`, the `seam`, every tier key beside `requested_tier_values`); the displayable content §5.3 requires
  (the bible's sections; per episode the ordered scene outline with story time, location, light and cast, the cliffhanger,
  the reveals) each beside its identity triple; the demand counts equal `demand_counts` of the stored list; the tier table
  equals the binding's; `cost_forecast` and `image_volume_projection` read `NOT_AVAILABLE`. A note naming a target
  outside `binding_units` is refused and nothing moves. **A real JSON Revise assembled from the payload** — the
  `decision` block plus the season, the action, a fresh key and the notes — is RECORDED (`202`); during the round the
  payload shows `state="revise"`, `replanning_now=[5]`, episode 5 `re_planning`, and the last finalization's demand list;
  after it a fresh activation; Approve leaves `STORY_LOCKED` with no activation, no decision fields and no blockers.
- **Blocked**: an open CRITICAL shows as the finding and as `approve_blockers` — and a refused Approve's `blockers`
  EQUAL the payload's (the callback stays the authority). **B-T8 e on Tab 3**: the CRITICAL finalization's
  post-promotion re-validation first reported (`season_promoted_psychology_missing`, episode 5) is on the view.
- **Before planning completes** (the partial view): no activation; episodes 1–2 `current`, 3–24 `missing`; the initial
  round as it runs (`state="planning"`, its members so far, the episodes being planned now, nothing deferred).
- **During a repair round** (phase-B §5.2 step 3): `replanning_now=[4]`, `deferred=[5..9]` while the chain advances;
  after the member's completion — a survivor ended the chain — the critic continuation stands with
  `deferred=[]`; the promotion that follows still reads as the SAME repair round; when it completes: `idle`, `PLANNED`,
  the gate open. Episode 4 is `re_planning` while its member is live.
- **`invalid_dependents` and "Revise these too"** (B-T10 b): after a Revise on episode 3 invalidates episode 4, the
  payload names `[4]` and the blocker `continuity-dependent — pack 4`; the action — one note per listed episode,
  assembled from the payload — is RECORDED through the route; after that round the payload is clean and Approve
  succeeds. **The impact preview** (B-T7 e): `[8]` on the view, the over-cap CRITICAL among the blockers, Approve
  refused with the same lines.
- **PB-12 on the view**: a scenario-built seam version whose threads carry the opposite label (written through the
  store) still answers the DERIVED status.
- **The golden shape**: `_GOLDEN` — every field of every model the view is made of, by name and type — equals the shape
  read from the models themselves (hand-written first, then confirmed by the run), and at the open gate every list B6
  renders is populated.
- **`handler_available`**: `true` in the staging composition; `false` over the SAME route when the staging app is built
  over a story service with an empty gate registry, nothing else in the payload differing.

**Mutation checks (L27)** — each guard reverted ALONE on a copy (`mut.sh`), all seven red on their own assertion:

| # | The guard reverted | The test that went red |
|---|---|---|
| m1 | the read model's owner probe (a foreign season answered) | `read_route` — the stranger's GET answered `200`, not `404` |
| m2 | the Approve-blocker preview | `open_critical` — `0 == 1` |
| m3 | the round's cause walk (a live job never read back to its round) | `blast_radius` — the stopped round's members |
| m4 | `deferred` (the undecided ceiling) | `blast_radius` — `deferred: []` against `[5..9]` |
| m5 | the derived seam status (the stored label shown) | `derived_status` — `['RESOLVED'] == ['OPEN']` |
| m6 | `invalid_dependents` | `revise_these_too` — `[] == [4]` |
| m7 | `impact_preview` | `impact_preview` — `[] == [8]` |

**The re-run list:** `tests/unit/api` — **34 passed** (`p12i-rerun-1`); `test_b3_end_to_end.py` +
`test_b4_end_to_end.py` — **27 passed** (`p12i-rerun-2`); `test_v3_story_lock_decisions.py` — **31 passed**
(`p12g-rerun-3`, 499 s, on the tree before this package's last view-only changes — the P13 sweep re-runs it on the final
tree).

**Shared test files (listed rows):** `X/unit/api/test_serve_entries.py` — `B2_HEAD_ROUTES` gains the read route; 54
routes, 23 V3 (the brief's numbers); `X/integration/v3/test_b4_end_to_end.py` — B4's end-to-end route pin reads the same
constant, so its own V3 count moves 22 → 23 and its docstring says so (words and one number; the assertion is unchanged
in kind). B3's and B4's other files are green unedited.

**Shared-registry edits (this package):** `S/review/v3_api.py` (one route + its docstring line), `S/story_v3/commands.py`
(one service method; nothing of B2's moved), `S/story_v3/story_lock_view.py` (new), the two test rows above. Nothing in
`S/core/`, `S/contracts/`, `S/llm/`, `S/workers/`, the UI modules or the registered prompt texts.

**Deviations (recorded):**
- Every case reads the ROUTE rather than the builder, so the base's red is the route's `404` (the first pass's three
  builder cases were red on an `ImportError`).
- The package grew from the first pass's four cases to ten: the brief's P12 list had rows without a case (a repair
  round's blast radius, `invalid_dependents`, the golden shape, `handler_available` in a composition without the handler).
- `tiers[]` is sorted by key (the binding's own order) — the first draft followed the effective table's own order.
- A fourth `round.state`, `planning`, names the initial round beside `idle` / `repair` / `revise`.

**Hand-off seam points from P12** (at this commit): the read route `S/review/v3_api.py:311` (JSON; human session;
owner-scoped), served by `build_services` and the staging app; the service method `S/story_v3/commands.py:241`; the
builder `S/story_v3/story_lock_view.py:687` and the models `StoryLockView :238`, `RoundView :223`, `BlastRadiusView :212`,
`TIER_VALUES :32`; the decision routes unchanged (`:111` JSON, `:142` the form — it carries one target-less note and
cannot express a STORY LOCK Revise) and the reopen routes unchanged (`:293` JSON, `:320` the form).

**Pending-ruling items:** 26 and 27 below. **Findings:** 14 below.

## P13 — B-T7..B-T10 end to end, the clause maps, and the gaps P11 had recorded

**As built.** Commit `c2e81e7`. **No production code changes** — one new file, `X/integration/v3/test_b5_end_to_end.py` (14
cases), and two additions to B5's own files: `test_v3_revise_round.py` gains `test_death_mid_chain_resumes_the_round` (P11's
owed L10 case on the plan member's completion) and `test_lock_order.py` gains the Revise-decision and the
scoped-bible-round conformance chains (P11's owed B-T6 m rows). No migration; no file of another package's is touched. The
note gains no pin (a test-only package): its header says so.

**Red — three kinds, each recorded for what it is.** A test-only package has nothing to turn red on its own base by nature.
- **On the base before the read route** — a pristine export of `ec9449d` (the P11 commit) with the worktree's WHOLE test tree
  over it, because the file imports P10's, P11's and P12's test modules (`red-p13-r1b`; `microdrama.__file__` proven from the
  export) — **2 failed, 12 deselected**, both behavioural: `test_the_whole_path_runs_end_to_end_through_the_staging_apps_own_calls`
  — the registered route set (53) is not `B2_HEAD_ROUTES` (54: B5's one read route is missing there);
  `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes` — `assert 404 == 200` on the read route.
  *(The first run, `red-p13-r1`, was on the P12 export `d3134df` and came back **2 passed** — correctly: that commit already
  serves the read route. Recorded so the line is not mistaken for a missed red.)*
- **By the missing entry point — not behavioural, said plainly.** `test_death_mid_chain_resumes_the_round` on `a0c8934` (the
  P9 commit): `NotAvailable: a STORY LOCK Revise's regeneration is not composed in this build; nothing was recorded`
  (`red-p13-r2` — 1 failed, 16 deselected). The two conformance chains on `c38ea15` (the P10 commit): `NotAvailable: a
  STORY LOCK Revise of a bible section or the seam is not composed in this build` (`red-p13-r3` — 2 failed, 50 deselected).
  Their behaviour landed with P10 and P11; what proves those tests DETECT a regression is the oracles they share with P6, P7
  and P11 — the settled-output replay and the exactly-once completion — which those packages mutation-checked.
- **The knob and the mutations** (below): every end-to-end case goes red when the handler, the registration or the line it
  depends on is removed.
Scratch commit of the final files: `wip/b5-p13-red` `8749e97`.

**Green (the final tree).** `X/integration/v3/test_b5_end_to_end.py` — **14 passed** (`p13-g1b`, 273 s);
`test_lock_order.py` + `test_v3_revise_round.py` under `-k "death_mid_chain or b5_revise_decision_chain or
b5_scoped_bible_round_chain"` — **3 passed** (`p13-g2`). `make lint` — "All checks passed!" + "807 files already formatted";
`make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK" (`p13b-lint.log`,
`p13b-contracts.log`). Nothing is scripted in the first, second, fourth and sixth cases; where a case needs a detail the
lane's own mock never produces it SCRIPTS ONE CALL over the lane's own mock of that call's frozen request (C-N17) and says so.

| The brief's P13 list | The case (`test_b5_end_to_end.py::`) and what it proved |
|---|---|
| intake → propose → LOCK Approve → bible → **all 24 episodes** → the season critic → promotion → finalization → `PLANNED` with a STORY LOCK activation open, through the staging worker's own two calls, **no scripting** | `test_the_whole_path_runs_end_to_end_through_the_staging_apps_own_calls` — the intake by `POST /v3/intake`, the LOCK Approve by the decision route, then `build_handlers(world)` + `world.runtime(handlers)`: 24 members `SUCCEEDED`, one critic (round 1) and one promotion `SUCCEEDED`, `demands` v1 + `story-lock` v1, ONE open activation, one `gate.opened`; `_assert_unscripted` over the lane's one gateway (it is the same object for the plan, critic and profile handlers — the one builder); the call kinds are exactly the season's seven; ten further cycles change nothing and make no call. **In 36 seconds, first run.** |
| **all 24 packs fully renderable** (location + light, wardrobe for every visible character, props with holder and state, TH/EN/ZH + emotion + an estimate per line) — B-T7 a | the same case: `_assert_fully_renderable` over the 24 packs read through the store. **The lane's own mock plans no scene prop** (counted: 0) — so the prop half is proved where it has something to check: `test_the_renderable_check_carries_a_held_prop_through_the_validated_boundary` — episode 5's re-plan SCRIPTED with one held, closed prop on its first scene, through the validated planning boundary: the stored pack carries it with its holder and its state, the demand list lists it with episode 5 and its scene (a fail-safe proof prop, pending-ruling item 10), the check passes over all 24 packs, and two in-memory controls show what it refuses (a holder that is no character of the episode; a visible character left undressed) |
| STORY LOCK Approve through the staging **app's own route** → N episode rows and `STORY_LOCKED` | `test_story_lock_approve_through_the_staging_apps_route_creates_the_episodes` — the season's own owner signed in; one `APPROVE` by `POST /v3/seasons/{id}/gates/STORY_LOCK/decision`: N rows, N `episode_tracks`, their child accounts, N binding rows, one provenance row, revision +1 and `content_revision` +1, no casting job (C's type is not registered there) |
| the staging app's route set is the B4 head's plus exactly B5's one read route | the whole-path case: `B2_HEAD_ROUTES` (54 routes, 23 V3), and the read route answers for the season the routes built |
| **the cadence selector never creates V3 episodes** (B-T9 e) | the Approve case: A6b's `w03-episode-cadence` and `w03-write` are driven on the `STORY_LOCKED` V3 season — the snapshot is unchanged and exactly N rows remain — **beside a V1 `SEASON_APPROVED` season with an approved proposal in the same database, which the same tick gives its first episode** (the selector ran) |
| Reject → `reopen_v3_gate` → Revise → Approve on a fresh activation with prior decisions preserved (B-T10 g, complete) | `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes` — all four by the staging routes: Reject (no authority, `PLANNED`, no episode); reopen (`202 REOPENED`, a FRESH activation over the recomputed binding — the same hash, no content moved); a Revise assembled from the read model's payload (its `decision` block + the season, the action, a fresh key, one note on episode 6 from `binding_units`); the Approve on the third activation → `STORY_LOCKED`, N rows; and the scope's rows read back in order — `SEASON_CONCEPT APPROVE`, `STORY_LOCK REJECT` (its reason kept), `REVISE` (its one note kept), `APPROVE`; three activations, each closed by exactly one decision |
| **the production app**: a STORY LOCK Revise through `serve --production`'s composition pins prompts that are registered there (B3's recipe — L28) | `test_the_production_apps_story_lock_revise_pins_registered_prompts` — the staging world is built with `register_b5_prompts` no-op'd (the registry holds NO B5 row), the owner submits the intake and the season is planned to 23 episodes; THEN the production app is built over the database — and the two B5 prompts are registered by that build itself (`owner_package='B5'`); the chain runs on to `PLANNED`; a tier-only STORY LOCK Revise by the production app's own route (https `TestClient`, the season's own owner) enqueues the round's critic with a pin that resolves to B5's registered text and hash; the round completes and the production app's Approve locks the scope |
| a worker restart mid-repair continues to finalization (L2) | `test_a_worker_rebuilt_after_every_cycle_mid_repair_reaches_finalization` — the critic's finding that starts the round is the ONE scripted call; then the composition is rebuilt from NOTHING after every cycle (no gateway record, handler or runtime survives) through the re-plan, the critic continuation, the promotion and the finalization — once; no `:a2` call exists |
| the reconciler on B5's calls (L18, L24) | `test_the_reconciler_reconstructs_b5_calls[season-critic\|bible-revision]` — a call recorded `SUBMITTED` by a worker that died before parking is `DONE_SETTLED`, never vanished; a fresh worker replays it: the job completes once, the call never accepted or polled again; the flow goes on (the promotion; the round's terminal critic) |
| `B_T7_CLAUSES` … `B_T10_CLAUSES`, `B_T6_JOIN_CLAUSES` and the re-proof map pin the maps in code | `test_b_t7_…`, `test_b_t8_…`, `test_b_t9_…`, `test_b_t10_…` and `test_b_t6_join_clauses_and_b5s_reproof_are_mapped_and_b4s_two_are_marked` — every label is the brief's (the text tables say the same labels), every named test exists in its module and imports as a callable, the fault points are `[episodes, attach, bindings, cd7]`, the reconciler twins are `[season-critic, bible-revision]`, B-T6's thirteen letters are covered exactly once across the join clauses, the re-proof and B4's two — **no clause waits on a ruling** (B-T9 f is P9's; B-T10 c's bible-section and seam halves are P11's). The tables: "The B-T7..B-T10 clause → test mappings" |
| the OB-3 oracle over every `story-v3-*` kind of B2–B5, autouse in B5's files (B-T6 h) | `test_the_ob3_oracle_is_autouse_in_every_b5_test_module_and_skips_no_call_kind` — all eleven B5 modules bind it; the nine kinds each resolve to exactly one step-input pin; an unmapped kind FAILS BY NAME |
| the V1-unchanged sweep | "The end-of-build sweep" |

**The gaps P11 had recorded, closed here.**
- `test_death_mid_chain_resumes_the_round` (`test_v3_revise_round.py`, L10 / B-T6 j on the Revise join): the REAL plan
  handler, fault-enabled, is driven on a claimed context until both results — the architect's and the translation's, the
  lane's own mocks over the persisted frozen requests — are settled, then dies at the boundary: no pack, no continuation,
  the job `RUNNING`, the closed activation not re-opened. Recovery = lease expiry → requeue → a fresh claim by a healthy
  composed worker: episode 5 written exactly once, the round's only new model call is its critic's, the round resumes to its
  terminal critic and the finalization (`p13-gap-a4`, 1 passed).
- The Revise decision's chain (a mixed command — one section note, one episode note — so the first member is the scoped
  bible job: `#1` → `#2a` → `#4` → the notes → `#5` the first-member enqueue) and the scoped bible round's chain (B3's
  completion transaction, the join's enqueue of the noted pack, the pack's completion, the terminal critic and the
  finalization), both under the enforce-mode tracer with no LO-1/LO-3/LO-5 event (`p13-gap-b`, 2 passed; `p13-g2`).

**Non-vacuity — the knob and the mutations** (each on the final file; `B5_E2E_MUTATION` is never set in a gate):

| # | What was removed | The cases that went red, on their own oracle |
|---|---|---|
| k1 | the season-critic handler from the composition (`no-critic-handler`) | the whole path ("did not reach the expected state in 3000 cycles"), the rebuilt worker ("did not finish the round"), the reconciler twin `[season-critic]` ("80 cycles") — **3 failed, 1 passed** (`p13k-critic`; `[bible-revision]` stays green by design) |
| k2 | the promote-profile handler (`no-profile-handler`) | the whole path and the rebuilt worker — **2 failed** (`p13k-profile`) |
| k3 | the bible handler (`no-bible-handler`) | the reconciler twin `[bible-revision]` — **1 failed, 1 passed** (`p13k-bible`) |
| m1 | `register_b5_prompts(db)` from `S/pipeline/production.py` | the production case — `assert [] == ['story_v3.bible_revision', 'story_v3.season_critic']` (`mut-p13b-production-unseeded`) |
| m2 | the binding rows of the Approve (`episode_ids` emptied after `create_v3_episodes_in`, `S/story_v3/story_lock.py`) | the Approve case and the re-entry case — `(24, 24, 0) == (24, 24, 24)` (`mut-p13b-approve-creates-nothing`, 2 failed) |
| m3 | a prop entry at the assembly (`S/story_v3/episode_assembly.py`) | the held-prop case — `(0, 0) == (1, 1)` (`mut-p13b-prop-skipped`) |
| m4 | the reconciler's `provenance` argument (`S/pipeline/world.py` — the label falls back to the reconciler's constant) | the reconciler twins — `assert 'LIVE_PROVIDER' == 'FAKE_SYNTHETIC'`, 2 failed (`mut-p13-recovered-provenance`) |

**A follow-up test commit — `262f854`.** B3's `CHECK.md` exists at the base (it did not at brief time; read in session 6). Its first
finding — a result the SCHEDULER recovered was labelled `LIVE_PROVIDER` where the worker labels the same offline call
`FAKE_SYNTHETIC` — is mirrored on B5's own calls: each reconciler twin now asserts the recovered call's provenance is the gateway's
label (`p13-prov` — 2 passed); with the reconciler's `provenance` argument removed both fail on that line (m4). Its other two
findings are B4's P0.6 seam and key rules, which every B5 handler inherits (lessons L33, L34).

**Deviations (recorded).**
- **The production app is built on the STAGING world's fake clock** (`_production_app_on`, B3's `_production_app` recipe with
  one argument more): production's default clock is the system clock, so a job its decision enqueues carries a `run_after`
  the fake-clock worker never reaches (the first run of the case sat 80 cycles on a `QUEUED` critic — a test-making fault,
  not a product one; a deployment shares one clock).
- **B-T7 a's prop half is not proved by the unscripted run**: the lane's own mock plans no scene prop, so the check would be
  vacuous there; the scripted held prop is where it has something to check. Whether every scene prop must name a holder is a
  pending-ruling item (B1's model allows `None`; the check requires a state always and a known holder when one is named).
- A held prop planned by the lane's architect is flagged `proof_prop` (P4's fail-safe), as every prop is.
- The rebuilt-worker case took 7 cycles, not "many": each cycle is a whole fresh worker, and four of the seven are a worker
  polling a call an earlier worker submitted — the threshold pins `>= 4`.

**The sweep's first red — a listed row in B4's B-T5 guard (`757dbef`, test-only).** Batch `sw-v31-2` failed ONE case:
`test_b_t5_planning_role.py::test_no_planning_module_names_a_forbidden_table_in_sql` — `assert ['story_lock.py'] == []`. B4's
source-scan guard pinned that NO module under `S/` imports `story_v3.reader` (the compatibility reader, whose legacy arm reads
`v2_contract_documents`); phase-B §5.4 PB-10 and B-T9 g require B5's STORY LOCK Approve to read every episode it creates back
through that reader in the same transaction, so `S/story_v3/story_lock.py:74` imports `read_episode_story`. The brief did not list
this flip. The pin now names exactly that importer and the one name it takes (`_READER_IMPORTERS`; `read_episode_story`, never
the whole module — any other importer or name is still red): the read-back runs on the owner app's connection, never the
planning role's, and a V3 season never reaches the legacy arm — the planning WRITER still opens none of the seven tables (the
scan's first assertion is unchanged, and B4's role runs in the same batch passed). The pure scan is green on the commit; the
whole file re-ran green at the chain's boundary (`sw-v31-2b` — 15 passed).

**The sweep's second and third reds — two more listed rows (test-only commits).**
- `sw-v34-23` — **1 failed, 11 passed**: `test_v3_tier_revalidation.py::test_an_unpromoted_extras_role_is_refused` — `Failed: DID NOT
  RAISE SchemaInvalid`. Not a product fault and not the file's default order: the sweep's planner lists a too-big file's node ids
  ALPHABETICALLY, which put the WRITING case that makes the second extras role eligible (`test_a_mixed_embedded_tier_and_episode_revise_…`)
  before the READ case on the module-scoped two-role scope the two shared (the fixture's own docstring said "consumes it (file order)").
  **Fix `430eb16`:** the writing case builds its own scope (`two_roles_own`), so the pair is order-independent — the same order that
  failed is green (`sw-v34-23b`, 2 passed, the junit confirms the writing case ran first) and the whole file passes (`sw-v34-23c`,
  13 passed). The planner now orders node-level items in FILE order.
- `sw-contract1-1` — **1 failed, 505 passed**: `tests/contract/core/test_core_public_surface.py::test_job_service_surface` — A3's pin of
  `JobService.enqueue`'s exact parameters; P9's authorized `lock_approval` keyword (OR-1 A) was not in it, and `tests/contract` was not
  in P9's re-run list (the brief's "A1's and A3's suites re-green" left out A3's contract file). **Fix `644c96f`:** the pin names the
  parameter and asserts it is keyword-only and OFF by default — what the ruling requires (`sw-contract1-1b`, 11 passed).

**Findings (recorded, not fixed):** 15, 16 and 17 below.

<!-- APPEND-PACKAGE-SECTIONS-HERE -->

## Design-note edits

The note is at **v0.6** (not committed; the main checkout's `v3-workflow/B5-design-note.md`). Every edit is
facts-only; no design was changed. Each is tagged in the note where it lands.

| Tag / row | Package | The edit |
|---|---|---|
| header | P1 | a `v0.6` line: anchors re-read at the build base; the `[b5-n]` convention; the five rulings RULED |
| N-A1 | P1 | the header's re-verification paragraph: `SeasonCriticStepInput :1104`, `story_v3_semantic_key :1161`, `lock_gate.py :126/:224/:302`, `bible.py :717/:828` (B4 moved them) |
| N-A2 | P1 | a new "Anchor refresh at the build base" paragraph: the compositions' registration sites at `73cd50e`; the untouched set |
| N-A3..N-A6 | P1 | §OR-3, §3.2, OR-3's item and OR-1's item: `prompts_b3.py:345`, `bible.py:244-261`, `bible.py:824-836` |
| `[b5-1]` | P1 | §0: 0084 taken by B-6; the eighteen applied-head sites; the two new cases; where the B1 tests sit now |
| `[b5-2]` | P2 | §1.5: both prompts in one module, `prompts_b5.py` (the note named `prompts_season_critic.py` for one) |
| `[b5-3]` | P2 | §1.5: the second prompt (OR-3 A), `story_v3.bible_revision` v1 — its render, its output shape over B3's own sub-schemas, its refusals |
| `[b5-4]` | P2 | §1.5: what the season critic prompt carries per pack and its size bound; the typed finding target |
| `[b5-5]` | P2 | §1.5: the pin on B4's terminal continuation; B4's absence pins flipped |
| `[b5-6]` | P3 | §4: the season rules as built — rule ids, the wardrobe rule as one tracked rule, the escalation rule's form |
| `[b5-7]` | P3 | §4: the §6.1 re-check over the folded chain; `episode_recap_source_mismatch` read apart |
| `[b5-8]` | P3 (+ the fix `093bd3a`) | §4: PB-13's catch at CRITICAL **for a promoted SPEAKER** (the fix restated it — the first reading said every appearing promoted presence); B4's critic's defaulted `effective_tiers` |
| `[b5-9]` | P3 | §4: closure revalidation's rule membership and scope |
| `[b5-10]` | P3 | §4: the repair membership (OR-4 A) and the preview's grammar |
| `[b5-11]` | P3 | §4: the report's fixed order |
| `[b5-12]` | P3 | §4: B4's rule 1 on a stale-hash constructed record (recorded, not fixed) |
| `[b5-13]` | P4 | §4 (a new P4 block): where a pack-minted id's logical key comes from — the key index over the stored model outputs |
| `[b5-14]` | P4 | the list as built: the promotion merge's id, voice usage, identity coverage's reading, `demand_counts`, the record |
| `[b5-15]` | P4 | the two-way check's named errors |
| `[b5-16]` | P4 | the proof-prop flag's gap in the records, handled fail-safe |
| `[b5-17]` | P5 | §2.1 (a new P5 block): the binding as built — the canonicalized packs, PB-9 verified before the seal, the member preimage and its canonical hash, the address and the version |
| `[b5-18]` | P5 | §2: finalization's entry points — the read phase, `finalize_in` on the caller's transaction, the initial-finalization predicate, the unchanged-members rule, `current_binding` |
| `[b5-19]` | P5 | §2 step 1: what the re-validation recomputes and what it carries forward; when a new season-report version is written |
| `[b5-20]` | P5 | §2.1: the provenance write and the resolver as built, with its named refusals |
| header | P7 | the `v0.6` paragraph lists the build's pins by package |
| `[b5-22]` | P7 | §1 (a new P7 block after `[b5-21]`): the joins' module and WHERE THE ROUND FACTS PERSIST (OR-2 A) — the critic's `continuation`, a profile job's `round_join`, an automatic member's `repair_decision` |
| `[b5-23]` | P7 | §1: what the critic's completion continues with — the four settle reasons and `automatic_rounds_used` (two automatic rounds at most; a failed critic's replacement never counts twice) |
| `[b5-24]` | P7 | §1: a repair round's first member through B4's own `_enqueue_member`; the critic job is the round's identity |
| `[b5-25]` | P7 | §1: the promotion caller — idempotent per (role, producing round, generation identity); a CANCELLED job is never deduped onto (the identity advances once) |
| `[b5-26]` | P7 | §1: **where a tier-only bible version's producing-round association is recorded** — the additive optional step-input carrier `_BibleProvenanceFields` on `PlanEpisodeStepInput` and `SeasonCriticStepInput`; the resolver's three answers |
| `[b5-27]` | P7 | §1: the promote fan-in and the `#4` predicate (a plain read before any job lock; `#4` only when it may finalize; the fail-closed line; the fault probe below the join) |
| `[b5-28]` | P7 | §1: the ONE join's automatic branch — the ledger over the round's ENQUEUED members, the persisted decision, the side-by-side rule |
| `[b5-29]` | P8 | §3 (a new P8 block): the STORY LOCK handler as built — `binding()` (the extension refusal first, the recomputed hash, the units and their order), `conditions()`, the Approve's order and its probes |
| `[b5-30]` | P8 | §3.2: the Revise refusals as built (`parse_revise`) and the fail-closed line until the round's members ship |
| `[b5-31]` | P8 | §3: the registration at the three `build_b2_gate_registry` sites |
| `[b5-32]` | P8 | §7: the reopen as built — gate-aware guards, the owner probe above the track lock |
| header | P8, P9 | the build pin list: P8 `[b5-29]`–`[b5-32]`, P9 `[b5-33]`–`[b5-34]` |
| `[b5-33]` | P9 | §3 (after the reopen pin): the CD7 seam as built — `LockApproval`, the `lock_approval` keyword and its proof, `GateBinding.lock_approval`, `_enqueue_casting`, the fourth probe |
| `[b5-34]` | P9 | the CD7 INSERT in the lock order: `#5`, its fence SHARE re-entrant on `#2a`; the cross-scope inversion fact for C |
| `[b5-35]` | P10 | §3 (a new P10 block after the reopen and CD7 pins): the Revise callback's round as built — the lifecycle guard, the synchronous tiers, the first member only, the critic for a tier-only round |
| `[b5-36]` | P10 | §6: `apply_tier_update` as built — the persistence locus, the seven refusals in order, and how "a demotion that would drop a voice or an identity demand" is read at the build base |
| `[b5-37]` | P10 | §6/§3.1: a tier-only bible version's provenance as P10 stamps it; B4's seam resolver learns the tier-only version |
| `[b5-38]` | P10 | §3.2: OR-5 A as built — the revision carrier and the notes as value lines in the architect prompt |
| `[b5-39]` | P10 | the round's round-independent facts; the tier-only critic's empty authorized set and what proves C-M18 for it |
| `[b5-40]` | P11 | §3.2: the noted-pack round as built — B4's ONE join, the carrier's set, Retry through B4's replacement |
| `[b5-41]` | P11 | §4 (a new P11 block): the scoped `story_v3.bible` round — its three step-input fields, the read phase, the call, the merge, the ladder, the critics, `complete_bible`'s scoped branch and `after_scoped_bible` |
| `[b5-42]` | P11 | the bundle rule: a scoped completion re-seals both documents |
| `[b5-43]` | P11 | the critic's report after a renumbered re-plan (two CRITICALs for one stale recap) |
| `[b5-44]` | P12 | §8.1 (a new subsection): where the read model lives and where its one route is served; owner scope; plain reads |
| `[b5-45]` | P12 | the full and the partial rendering, one shape |
| `[b5-46]` | P12 | `version_status`'s four values and their precedence |
| `[b5-47]` | P12 | the round read through its cause chain; `state`'s four values; the blast radius's two lists; a blocked round reads `idle` |
| `[b5-48]` | P12 | the seam threads' status on the view is the derived one (PB-12) |
| `[b5-49]` | P12 | `binding_units` from the handler's `unit_index`; `tiers[]` sorted by key |
| `[b5-50]` | P12 | `approve_blockers` mirror the callback's (a)–(c), never (d) |
| `[b5-51]` | P12 | `invalid_dependents` / `impact_preview` and a finding's `target.episode_number` |
| `[b5-52]` | P12 | `handler_available` |
| header | P12 | the build pin list: P12 `[b5-44]`–`[b5-52]` |
| header | P13 | the build pin list: P13 pins none (a test-only package; its proof is this report's P13 section) |
| header | P11 | the build pin list: P11 `[b5-40]`–`[b5-43]` |
| header | P10 | the build pin list: P10 `[b5-35]`–`[b5-39]` |
| `[b5-21]` | P6 | §1.5 (a new P6 block): the handler as built — the read phase over finalization's own read with B4's cast index, the typed target validated by name, the two phases, the twice-refused in-flight change, the result's round facts, the replacement, the composition |

## Pending-ruling items

Each is a default the build chose where the note or the spec left a choice; none stopped a package.

1. **OR-1..OR-5** — all RULED (`DECISIONS.md`, 25 Nov 21:00Z); none pending.
2. **The caps `create_v3_episodes_in` runs at** (P8/P9): the helper's defaults (`per_episode_base_cap_micro_usd=10_000_000`, `production_step_cap_micro_usd=2_000_000`).
3. **What the season critic prompt carries per pack, and its size bound** (P2, `[b5-4]`): per-field clips (title 160, synopsis 600, scene 200, a psychology state 150, promise 360, a payoff-debt line 240, escalation 360, the beat 360), at most 6 psychology entries / 3 payoff-debt lines / 8 reveals / 6 settled debts; an episode's outline ≤ 7,000 characters; the prompt ≤ 250,000.
4. **Where a tier override persists, and which keys the tier controls may edit** (P10, `[b5-36]` — built): a NEW VERSION of the document that already carries the key's tier — the bible for an embedded character, the standalone `CharacterProfile` for a promoted one; the controls may edit every key of the effective tier table EXCEPT an unpromoted extras role (refused by name). **The demotion refusal's reading needs confirmation:** the as-built derivation mints a voice for every speaker and an identity for every character whatever the tier, so "a demotion that would leave a speaker without a voice demand" is built as the promotion validation re-run (N22) — a demotion to `EXTRA` of a character that speaks, is framed `RECOGNISABLE` in two scenes or appears in two episodes is refused.
5. **Where a tier-only bible version's producing-round association is recorded** (P7, `[b5-26]` — built as the brief's
   first option): an additive optional step-input carrier (`bible_version_written` / `bible_producing_round`, both or
   neither) on the plan and critic step inputs — no table, no record field; P10's decision transaction writes it.
6. **Whether the read model should be a generated contract** (P12, `[b5-44]` — built as plain `ContractModel`s
   outside `S/contracts/`, so `make contracts-check` does not move; the test file's `_GOLDEN` is the contract B6
   builds against until a ruling).
7. **"An escalation step regresses" read mechanically** (P3, `[b5-6]`): a later episode's escalation prose returning to an earlier episode's step after the one before it moved off that step (case-folded, whitespace-collapsed equality). MAJOR.
8. **The recap's `recap_source` pin is read apart in the season re-check** (P3, `[b5-7]`): after a re-plan a stored later pack's pin names a superseded predecessor by construction; the recap's content rules against the new predecessor decide. Counting the pin would invalidate every successor of a re-planned episode and make the note's "non-invalidated packs survive" unreachable.
9. **PB-13's catch is CRITICAL in the season report** (P3, `[b5-8]`; **restated by the fix `093bd3a`**): a promoted character that SPEAKS in an episode with no psychology entry — `season_promoted_psychology_missing` — blocks Approve (the brief's S3 names it among the CRITICALs); a promoted presence that only appears keeps B4's MAJOR `episode_psychology_missing`, where phase-B §6.1 lists a missing psychology entry as MAJOR for a bible character. P3's first reading lifted every appearing promoted presence; the fix commit's section says why it was narrowed.
10. **The proof-prop flag (C-N2) has no typed source** (P4, `[b5-16]`): a V3 pack carries no beat→prop link (B1's mapping dropped V2's `PackBeat.proof_object_ids`; B4's architect output contract never asks for it). B5 flags every prop any scene uses — nothing is droppable. A ruling is needed for a per-beat flag: a typed field on the V3 beat (a record-model change, B1's contract bump) or an architect-output field B4 would have to add.
11. **Where a pack-minted demand id's key is recovered from** (P4, `[b5-13]`): the stored model outputs (the bible generation's and every plan attempt's), read by the finalization's read phase — a reader over `llm_invocations`, not over the story documents alone. The note's §2.2 did not say.
12. **An identical re-finalization keeps the binding's version** (P5, `[b5-18]`): when a re-finalization's member set equals the current binding's, the current binding version stays (and an unchanged demand list keeps its version) — no version churn for an identical binding; changed members write the next version under the same address. The brief's P5 row asks for "the version advancing on re-finalization under an unchanged `content_revision`", which holds whenever a member changed (every Revise round, every changed critic report).
14. **A season that changed while the critic's call was in flight** (P6, `[b5-21]`): the first refusal is A0's idempotency rule (the critic renders every episode, so the re-freeze differs — the job is recorded `FAILED` / `IDEMPOTENCY_CONFLICT` after the reconciler settled the call); behind it B5's standing check (`SEASON_CRITIC_INPUT_CHANGED`) covers a change that leaves the bytes alone. Either way nothing is written and the operator's Retry is the path.
15. **The season critic's finding targets persist in B1's own vocabulary** (P6, `[b5-21]`): `CriticTargetV3.kind` admits `pack | scene | beat | line | season`, so a debt / character / section / seam-thread target persists as `("season", <ref>)` and an episode target as `("pack", "<n>")`; the episode a non-episode target names rides its evidence.
13. **What finalization's step 1 carries forward** (P5, `[b5-19]`): the LLM findings, the closure findings and the over-cap preview are carried as the critic's completion wrote them; every deterministic season rule is recomputed against the effective profiles and tiers and replaces what the critic's pass wrote. A closure finding is not re-derived at finalization (no pack changes between the critic's completion and finalization — only promotions do).
16. **A side-by-side automatic round** (P7, `[b5-28]`): OR-4 A decides at each member's completion whether the NEXT
    episode is required; it does not say what a second live member of the same round does. B4's helper can enqueue one
    (a fan-out); production never does. Built: the join waits for it and the LAST completion carries the round's one
    terminal — B4's own discipline. In that shape each member's persisted `repair_decision` is computed from its own
    episode.
17. **A later critic round never dedupes onto a CANCELLED promotion job** (P7, `[b5-25]`): a job cancelled for stale
    content has no Retry path, so the scope's generation identity advances once and the job stands under a fresh key.
    The alternative — leaving the role unpromoted until an operator acts — has no surface to act from.
18. **A role's promotion job standing under an OLDER bible round** (P7): the semantic key carries the producing round, so
    a critic round over a NEWER bible version enqueues a second job for the role (the profile is written twice, with a
    re-finalization). Reachable only once P11's scoped bible round produces a later version before STORY LOCK; noted
    for that package.
19. **What else `apply_tier_update` refuses** (P10, `[b5-36]`): a note asking for the tier the key already has; a tier update that makes the demand derivation raise; one that introduces a CRITICAL in the season critic's deterministic checks (a CRITICAL the scope already carried does not refuse).
20. **B4's seam resolver and the tier-only bible version** (P10, `[b5-37]`): a bible version the scope's job rows record as a tier-only write inherits the seam of the version it derives from (`episode_assembly.seam_for_bible_version`, a listed row outside the brief's list — the only alternative was a mixed embedded-tier Revise that stalls the gate).
21. **A tier-only Revise's critic carries an EMPTY authorized set** (P10, `[b5-39]`): nothing was regenerated, so the critic's completion runs no closure revalidation for it; the proof of C-M18 is that every pack keeps its exact identity triple across the round.
22. **Two embedded tier notes in one Revise** (P10): the first resolves the predecessor's producing round and the second reuses it — both versions are written in the one decision transaction, before any job carries the pair.
23. **The revision call's pin is its own field** (P11, `[b5-41]`): `BibleStepInput.revision_prompt_ref` — the OB-3 oracle P2 committed maps the call kind to that name; B3's `prompt_ref` stays B3's on a scoped job.
24. **A seam-only Revise re-versions the bible** (P11, `[b5-42]`): the scoped completion writes both documents as B3's bundle, so the bible gains a version whose content is byte-identical.
25. **A targeted seam's threads keep their current status** (P11): the status is derived from the packs' effects and is never the model's; B3's generation stamps every thread `OPEN` because no pack exists then.
26. **A round blocked on a FAILED or CANCELLED member reads `idle` on the read model** (P12, `[b5-47]`): no planning
    job is live then. The blocked state and its Retry action are A5's `progress.json`; a `blocked` round state (with
    the failed member named) is a B6 card or a ruling — the read model's cause-chain rule extends to it.
27. **`tiers[]` and the tier units are sorted by key** (P12, `[b5-49]`) — the binding's own order (§2.1), so B6 can
    read a tier unit and its table row side by side.
28. **Must every scene prop name a holder?** (P13, B-T7 a): the brief's "props with holder and state" reads as yes, B1's
    `PropRefV3.holder_character_demand_id` allows `None` (an unheld prop on a table is renderable). Built: the renderable
    check requires a state always and a known holder when one is named. A ruling makes the holder mandatory.

## Findings (recorded, not fixed — for the orchestrator's cards)

1. **(B4, the three BLOCKING findings of its check, `chains/b4/CHECK.md`, NO-GO at `73cd50e`)** — mirrored as lessons L29–L31 below; B4's own code is not touched beyond the listed rows.
2. **A job CANCELLED for stale content has no Retry path and projects no wait** (B2's finding 7's and B3's finding 1's class) — now also a `season_critic`, a scoped `bible` or a `promote_profile` job.
3. **The handler's architect-side checks pass the speaker-cap and emotion defects** (P3): B1's `_pack_rules` run only once the translation is applied, so through the real handler the named refusal follows the TRANSLATION call (three attempts → `FAILED`). Correct, but a test that scripts only the architect call sees the job parked on the translation forever.
4. **B4's rule 1 is blind to after-validator errors on a stale-hash `model_construct`ed record** (P3, `[b5-12]`): pydantic 2.12 stops at the record's hash-seal error before `_pack_rules` runs, so `episode_model_invalid` sees nothing there — the 4th distinct `location_key` has no re-stating rule in B4's critic. Reachable only by a record built without validation AND without a recomputed hash; the validated planning boundary refuses it (proved in P3).
5. **A surviving later pack's stored continuity state is the one derived at its own completion** (P3): after an earlier episode is re-planned, a later pack that survives keeps a `continuity:<scope>:<n>` record derived from the OLD chain; the season rules fold the new chain (so their verdict is right), and the binding binds the stored records (PB-9's pin holds — each names its own pack). Whether finalization should re-derive and write a survivor's continuity is not in the note or the spec.
6. **The production composition composes no `StoryV3Service`** (no intake or reopen route there — B2's) and **binds no story replacement factory** (B2's and B3's) — recorded, not fixed.
7. **A5's `_TAB_STAGE_JOBS` names no `story_v3.*` type** (B6's row).
8. **A job enqueued by a pre-B5 deployment carries no critic pin and can never succeed** (B3's finding 2's class).
9. **No typed beat→prop link in a V3 pack** (P4): phase-B §4.3's proof-prop flag and B1 §2.3's mapping (`PackBeat.proof_object_ids` → the demand list's flag) both presume the architect says which props a beat depends on; `PackBeatV3` has no such field and B4's output contract never asks. Built fail-safe in B5 ("Pending-ruling items" 10).
10. **A pack-minted demand's key is recoverable only from the stored model outputs** (P4): `llm_invocations.structured_output_text` is the sole place an outfit / appearance-state / prop key survives its assembly; the records keep ids. If outputs are ever pruned, the demand list of that season can no longer be derived.
11. **B4's contract admits a non-contiguous `automatic` carrier** (P7): `PlanEpisodeStepInput` accepts any distinct set
    containing the job's episode; a hand-enqueued round of that shape ends with one terminal whose round number depends
    on completion order. No production producer creates it; B4's pinned contract test (`(3, 7)` is valid) is untouched.
12. **`run.sh`'s finished-unit hand-off never matched** (P7, tooling): systemd appends `.scope` to a `--scope` unit's name,
    so `B5_SKIP=b5-run-<name>` skipped nothing and a chain's next batch was refused at random while the previous unit
    lingered with a task. Fixed in this session's chain scripts; `/tmp/claude-0/b5-work/run.sh`, `red.sh` and `mut.sh`
    still print the refusal — pass the `.scope` name.
13. **A positive control by timer is blind** (P7): "still alive after N seconds while a row is held FOR UPDATE" cannot
    tell waiting from working, and an implicit foreign-key share on the held row satisfies a lock-wait probe too. The
    sound probe observes the waiter blocked on the HOLDER'S pid under a `FOR NO KEY UPDATE` hold (A2's
    `test_budget_concurrency` pattern, narrowed). B3's two `#4` positive controls in `test_lock_order.py` (`:3315`,
    `:3536` at the base) still use the timer form — a card: re-prove them the same way.
14. **The production composition serves no STORY LOCK read route** (P12 — finding 6's class, for B6): the Tab 3 read
    model rides `services.story_v3`, which `build_production_world` does not compose, so a production deployment has the
    decision route (the STORY LOCK decisions work there since P8) but no payload to render the tab from. A
    `StoryV3Service` in the production composition closes it (B2's gap).
15. **The lane's own architect mock plans no scene prop** (P13, B-T7 a): every unscripted pack's scenes carry
    `"props": []`, so "props with holder and state" is never observed on a season planned through the staging lane — the
    renderable check's prop half is proved by a SCRIPTED held prop instead. B6's tab and C's render path meet no prop from
    the lane until its mock plans one (B4's mock; a card).
18. **A3 pins `JobService.enqueue`'s signature exactly, and a seam edit must update that pin** (`tests/contract/core/test_core_public_surface.py`):
    P9's re-run list named A1's and A3's `tests/unit`/`tests/integration` files, not `tests/contract`, so the pin stayed red from P9 to the
    end-of-build sweep (fixed in `644c96f`). A brief that authorizes a seam edit should name that contract file in the package's re-run list.
19. **A module-scoped scope shared by a read case and a writing case is order-dependent** (P10's tier file; found by the sweep's alphabetical
    node order, fixed in `430eb16`). The codebase's own convention — writing cases keep their own scope — is the rule; say it in the fixture.
17. **B4's B-T5 guard and PB-10's read-back meet in one import** (P13, the sweep's first red): `test_no_planning_module_names_a_forbidden_table_in_sql`
    pinned "no module under `S/` imports the compatibility reader"; the STORY LOCK Approve must read each new episode back through
    it (`story_lock.py:74`). The pin now names that one importer (`757dbef`). If the orchestrator wants the read-back to live outside
    `S/story_v3/` — so the writer package imports no reader at all — that is a ruling, not a B5 fix.
16. **The scoped `story_v3.bible` job's replacement Retry is not exercised** (P11, recorded there; restated): a FAILED
    scoped job retried through B3's bound factory with its revision carrier intact has no case of its own. The plan
    member's and the critic's retries have theirs.

## The B-T7..B-T10 clause → test mappings, with B-T6's split

Every clause of phase-B §12's four B5 rows names its file and cases — rendered from the maps the code pins
(`X/integration/v3/test_b5_end_to_end.py`: `B_T7_CLAUSES`, `B_T8_CLAUSES`, `B_T9_CLAUSES`, `B_T10_CLAUSES`,
`B_T6_JOIN_CLAUSES`, `B_T6_REPROOF`, `B_T6_B4_OWN`, each beside its text table; `test_b_t7_…`, `test_b_t8_…`,
`test_b_t9_…`, `test_b_t10_…` and `test_b_t6_join_clauses_and_b5s_reproof_are_mapped_and_b4s_two_are_marked` check that every
named test exists and that the labels are the brief's). Labels are the brief's. **No clause waits on a ruling:** OR-1..OR-5
are RULED, B-T9 f is P9's and B-T10 c's bible-section and seam halves are P11's. All files are under `X/integration/v3/`.

### B-T7 (V3-AT-3)

Every clause names its file and cases. No clause waits on a ruling.

| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **a** — all 24 packs fully renderable | `test_b5_end_to_end.py` :: `test_the_whole_path_runs_end_to_end_through_the_staging_apps_own_calls`; `test_b5_end_to_end.py` :: `test_the_renderable_check_carries_a_held_prop_through_the_validated_boundary`; `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` |
| **b** — defects come from scenario scripts or new pack versions, never row edits | `test_v3_season_rules.py` :: `test_a_replan_twin_built_through_the_planning_boundary_adds_no_finding`; `test_v3_season_rules.py` :: `test_each_model_refused_defects_raw_candidate_is_refused_by_name_at_the_planning_boundary`; `test_v3_season_join.py` :: `test_each_invalidated_dependent_replans_in_order_until_a_survivor_ends_the_chain`; `test_b5_end_to_end.py` :: `test_the_renderable_check_carries_a_held_prop_through_the_validated_boundary` |
| **c** — the critic catches each injected defect | `test_v3_season_rules.py` :: `test_a_premature_secret_and_a_recap_naming_an_absent_beat_fire_in_the_recheck`; `test_v3_season_rules.py` :: `test_an_outfit_change_inside_a_scene_needs_a_wardrobe_change_effect`; `test_v3_season_rules.py` :: `test_an_outfit_change_across_a_scene_break_on_one_story_day_contradicts_the_history`; `test_v3_season_rules.py` :: `test_each_model_refused_defect_fires_in_the_pure_critic`; `test_v3_season_rules.py` :: `test_each_model_refused_defects_raw_candidate_is_refused_by_name_at_the_planning_boundary`; `test_v3_season_rules.py` :: `test_an_unpaid_debt_at_the_finale_is_critical_unless_a_seam_thread_holds_it`; `test_v3_season_rules.py` :: `test_a_seam_thread_resolved_in_the_finale_fires_through_the_settlement_effects`; `test_v3_season_rules.py` :: `test_a_settlement_or_a_seam_thread_naming_an_unknown_debt_is_critical`; `test_story_v3_season_critic.py` :: `test_the_happy_path_writes_one_season_report_and_completes_in_tx`; `test_v3_season_join.py` :: `test_a_pack_naming_critical_starts_one_repair_round_whose_range_is_a_ceiling` |
| **d** — the wardrobe-day and RESOLVED findings fire through typed effects | `test_v3_season_rules.py` :: `test_an_outfit_change_inside_a_scene_needs_a_wardrobe_change_effect`; `test_v3_season_rules.py` :: `test_an_outfit_change_across_a_scene_break_on_one_story_day_contradicts_the_history`; `test_v3_season_rules.py` :: `test_a_seam_thread_resolved_in_the_finale_fires_through_the_settlement_effects`; `test_v3_season_rules.py` :: `test_the_seam_status_label_is_ignored_both_ways`; `test_v3_story_lock_view.py` :: `test_a_seam_thread_shows_its_derived_status_never_its_stored_label` |
| **e** — six affected episodes re-plan, seven stops with an impact preview | `test_v3_season_rules.py` :: `test_the_repair_range_is_a_ceiling_of_six_and_the_chain_stops_at_a_survivor_the_finale_or_the_cap`; `test_v3_season_rules.py` :: `test_the_seventh_member_is_the_impact_preview_in_a_pinned_grammar`; `test_v3_season_join.py` :: `test_six_affected_episodes_replan_and_the_seventh_is_previewed`; `test_v3_season_join.py` :: `test_the_impact_preview_is_persisted`; `test_v3_story_lock_view.py` :: `test_an_impact_preview_is_on_the_view_and_blocks_approve` |
| **f** — a recap naming a beat absent from episode n-1 is CRITICAL | `test_v3_season_rules.py` :: `test_a_premature_secret_and_a_recap_naming_an_absent_beat_fire_in_the_recheck`; `test_v3_revise_round.py` :: `test_an_invalid_dependent_is_reported_not_regenerated_and_blocks_approve_until_revised` |
| **boundary** — the B5-5 boundary: phase 1 leaves no completion write; bad output never spends the budget | `test_story_v3_season_critic.py` :: `test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards`; `test_story_v3_season_critic.py` :: `test_a_provider_reason_deferral_in_phase_one_leaves_no_completion_write`; `test_story_v3_season_critic.py` :: `test_a_lease_loss_in_phase_one_leaves_no_completion_write`; `test_story_v3_season_critic.py` :: `test_an_invalid_critic_output_is_a_new_call_id_and_never_a_repair_round` |

### B-T8 (V3-AT-4)



| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **a** — demand-list completeness, no orphan demand | `test_v3_demand_list.py` :: `test_the_list_is_complete_both_ways_with_exactly_each_episodes_and_scenes`; `test_v3_demand_list.py` :: `test_an_unresolved_reference_and_an_unused_demand_are_each_a_named_error`; `test_v3_demand_list.py` :: `test_a_character_no_scene_uses_is_no_orphan_demand`; `test_v3_story_lock_binding.py` :: `test_the_initial_finalization_commits_the_edge_the_documents_and_the_activation`; `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` |
| **b** — IDs stable across a Revise that keeps the item | `test_v3_demand_list.py` :: `test_ids_are_stable_across_a_replan_that_keeps_the_item`; `test_v3_revise_round.py` :: `test_demand_ids_are_stable_across_an_episode_revise` |
| **c** — one promotion, exactly one promote_profile call | `test_v3_season_join.py` :: `test_one_promotion_enqueues_exactly_one_profile_job_and_the_last_member_finalizes`; `test_v3_tier_revalidation.py` :: `test_a_mixed_embedded_tier_and_episode_revise_still_reaches_promotion` |
| **d** — the EXTRAS_ROLE demand merges into the CHARACTER demand | `test_v3_demand_list.py` :: `test_the_promotion_merge_is_one_character_demand_with_the_roles_lineage`; `test_v3_story_lock_binding.py` :: `test_finalization_persists_the_post_promotion_findings_and_binds_that_report` |
| **e** — a newly promoted speaker with missing psychology is caught by finalization | `test_v3_season_rules.py` :: `test_a_newly_promoted_speaker_with_no_psychology_entry_is_caught_under_the_effective_tiers`; `test_v3_story_lock_binding.py` :: `test_finalization_persists_the_post_promotion_findings_and_binds_that_report`; `test_v3_season_join.py` :: `test_one_promotion_enqueues_exactly_one_profile_job_and_the_last_member_finalizes`; `test_v3_story_lock_decisions.py` :: `test_an_open_critical_disables_approve_only`; `test_v3_tier_revalidation.py` :: `test_with_an_open_critical_a_revise_succeeds_where_approve_is_refused`; `test_v3_story_lock_view.py` :: `test_a_critical_first_reported_by_finalization_is_on_the_view` |
| **d5-join** — the D5 join: two last-promote completions, one finalization; death at the boundary | `test_v3_season_join.py` :: `test_two_concurrent_last_promote_completions_finalize_exactly_once`; `test_v3_season_join.py` :: `test_death_after_the_join_replays_and_finalizes_exactly_once` |

### B-T9

**f** (the CD7 clause) is built and proved — OR-1 is RULED A (P9); no clause is waiting.

| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **a** — all N episode rows, tracks, accounts and bindings in one transaction | `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction`; `test_b5_end_to_end.py` :: `test_story_lock_approve_through_the_staging_apps_route_creates_the_episodes` |
| **b** — fault injection at four points | `test_v3_story_lock_decisions.py` :: `test_each_fault_point_rolls_back_everything` |
| **c** — after each fault every count, the activation and both revisions are unchanged | `test_v3_story_lock_decisions.py` :: `test_each_fault_point_rolls_back_everything`; `test_v3_story_lock_decisions.py` :: `test_a_refused_attach_rolls_the_decision_back` |
| **d** — content_revision bumps | `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction`; `test_b5_end_to_end.py` :: `test_story_lock_approve_through_the_staging_apps_route_creates_the_episodes` |
| **e** — the cadence selector never creates V3 episodes | `test_b5_end_to_end.py` :: `test_story_lock_approve_through_the_staging_apps_route_creates_the_episodes` |
| **f** — with a registered casting stub exactly one job exists after Approve | `test_v3_story_lock_decisions.py` :: `test_the_cd7_job_carries_its_work_id`; `test_v3_story_lock_decisions.py` :: `test_the_cd7_job_is_fenced_at_the_post_approve_revision_and_reaches_its_handler`; `test_v3_story_lock_decisions.py` :: `test_each_fault_point_rolls_back_everything`; `test_v3_story_lock_decisions.py` :: `test_without_the_registered_type_no_casting_job_is_enqueued` |
| **g** — every new episode reads through the compatibility reader; the pack is byte-unchanged | `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction` |
| **step-4** — step 4 starts only when C's handler registers: CAST_LOCK answers NOT_AVAILABLE | `test_v3_story_lock_decisions.py` :: `test_cast_lock_answers_not_available_and_no_cast_activation_opens` |

### B-T10

**c**'s bible-section and seam halves are built (OR-3 A; P11).

| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **a** — a Revise on episode k regenerates only k | `test_v3_revise_round.py` :: `test_a_revise_on_episode_k_regenerates_only_k` |
| **b** — an invalid dependent blocks Approve until 'Revise these too' | `test_v3_season_rules.py` :: `test_revalidate_forward_flags_exactly_the_later_packs_that_fail_the_new_continuity`; `test_v3_revise_round.py` :: `test_an_invalid_dependent_is_reported_not_regenerated_and_blocks_approve_until_revised`; `test_v3_story_lock_view.py` :: `test_invalid_dependents_name_the_episodes_of_revise_these_too` |
| **c** — one bible-section Revise, one seam Revise, one tier Revise: the rest survive | `test_v3_revise_round.py` :: `test_one_bible_section_revise_regenerates_only_the_noted_section`; `test_v3_revise_round.py` :: `test_one_seam_revise_replaces_the_seam_and_keeps_the_bible_content`; `test_v3_tier_revalidation.py` :: `test_a_tier_only_revise_applies_its_update_in_the_decision_transaction` |
| **d** — the tier Revise goes through the real decision route, under the decision context | `test_v3_tier_revalidation.py` :: `test_a_tier_only_revise_applies_its_update_in_the_decision_transaction`; `test_b5_end_to_end.py` :: `test_the_production_apps_story_lock_revise_pins_registered_prompts` |
| **e** — a demotion that would drop a voice or identity demand is refused | `test_v3_tier_revalidation.py` :: `test_a_demotion_to_extra_is_refused_and_the_decision_rolls_back`; `test_v3_tier_revalidation.py` :: `test_a_demotion_that_drops_neither_voice_nor_identity_succeeds` |
| **f** — an open CRITICAL disables Approve while Revise and Reject stay usable | `test_v3_story_lock_decisions.py` :: `test_an_open_critical_disables_approve_only`; `test_v3_tier_revalidation.py` :: `test_with_an_open_critical_a_revise_succeeds_where_approve_is_refused` |
| **g** — Reject, reopen, Revise on a fresh activation, prior decisions preserved | `test_v3_reopen_gate.py` :: `test_reopen_at_story_lock_opens_a_fresh_activation_over_the_recomputed_binding`; `test_v3_story_lock_decisions.py` :: `test_reject_records_no_authority_and_leaves_the_scope_reenterable`; `test_b5_end_to_end.py` :: `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes` |
| **mixed** — the mixed tier-plus-pack round | `test_v3_tier_revalidation.py` :: `test_the_mixed_tier_plus_pack_round_runs_the_tier_now_and_the_pack_later` |
| **provenance** — the lock-approval provenance chain | `test_v3_story_lock_binding.py` :: `test_the_resolver_answers_the_exact_approved_binding_across_same_fence_versions`; `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction` |

### B-T6's join clauses on B5's joins (i, j, k)



| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **i** — two concurrent completions of the last members, exactly one continuation | `test_v3_season_join.py` :: `test_two_concurrent_last_promote_completions_finalize_exactly_once`; `test_v3_season_join.py` :: `test_two_concurrent_completions_of_the_last_two_members_enqueue_exactly_one_critic_job` |
| **j** — process death at the commit boundary leaves no half-finished join | `test_story_v3_season_critic.py` :: `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_season_join.py` :: `test_death_after_the_join_replays_and_finalizes_exactly_once`; `test_v3_revise_round.py` :: `test_death_mid_chain_resumes_the_round`; `test_v3_revise_round.py` :: `test_death_at_the_scoped_bible_commit_boundary_replays_the_settled_output_once` |
| **k** — a failed or cancelled sibling never satisfies the join | `test_v3_season_join.py` :: `test_a_failed_or_stale_cancelled_profile_sibling_never_satisfies_the_join`; `test_v3_season_join.py` :: `test_a_failed_or_cancelled_required_member_blocks_the_join`; `test_v3_revise_round.py` :: `test_a_failed_member_blocks_the_chain_and_its_retry_resumes_it`; `test_v3_revise_round.py` :: `test_a_cancelled_member_blocks_the_chain_and_has_no_retry` |

### B-T6 re-proved on B5's calls and chains (a–e, h, l, m)

**f and g are B4's clauses — B4 owns them** (its episode limits; its critic switch); B5 re-proves neither. Their home is B4's own map test.

| Clause (the brief's label) | Tests — file :: case |
|---|---|
| **a** — a crash mid-call resumes by logical_call_id, no second model call | `test_story_v3_season_critic.py` :: `test_a_mid_call_crash_is_resumed_by_logical_call_id_with_one_accept`; `test_v3_revise_round.py` :: `test_death_at_the_scoped_bible_commit_boundary_replays_the_settled_output_once`; `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls` |
| **b** — invalid output is a new attempt | `test_story_v3_season_critic.py` :: `test_an_invalid_critic_output_is_a_new_call_id_and_never_a_repair_round`; `test_story_v3_season_critic.py` :: `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt`; `test_v3_revise_round.py` :: `test_an_invalid_revision_output_is_a_new_attempt` |
| **c** — QUOTA_5H parks WAITING_QUOTA with retry_at | `test_story_v3_season_critic.py` :: `test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards`; `test_v3_revise_round.py` :: `test_the_revision_call_parks_on_a_quota_or_provider_refusal` |
| **d** — provider-reason refusals park WAITING_PROVIDER | `test_story_v3_season_critic.py` :: `test_a_provider_reason_deferral_in_phase_one_leaves_no_completion_write`; `test_v3_revise_round.py` :: `test_the_revision_call_parks_on_a_quota_or_provider_refusal` |
| **e** — a stale fence result is quarantined | `test_story_v3_season_critic.py` :: `test_a_stale_critic_result_is_never_written_as_current`; `test_story_v3_season_critic.py` :: `test_a_season_that_changed_while_the_call_was_in_flight_is_never_written_as_current`; `test_v3_revise_round.py` :: `test_a_stale_scoped_bible_result_writes_nothing_and_continues_nothing` |
| **h** — every frozen call carries a prompt_ref and re-renders byte-for-byte | `test_v3_season_critic_prompts.py` :: `test_each_render_reproduces_the_registered_prompt_byte_for_byte`; `test_v3_season_critic_prompts.py` :: `test_each_revision_render_reproduces_the_registered_prompt_byte_for_byte`; `test_story_v3_season_critic.py` :: `test_a_recovered_handler_re_renders_the_frozen_bytes`; `test_b5_end_to_end.py` :: `test_the_ob3_oracle_is_autouse_in_every_b5_test_module_and_skips_no_call_kind` |
| **l** — a handler returning CompletedInTransaction is never finished twice | `test_story_v3_season_critic.py` :: `test_the_happy_path_writes_one_season_report_and_completes_in_tx`; `test_v3_revise_round.py` :: `test_a_completed_scoped_bible_job_is_never_finished_twice` |
| **m** — the tracer records the chain with no LO-1/LO-5 event | `test_lock_order.py` :: `test_b5_critic_completion_chain_conforms_with_no_lo1_or_lo5_event`; `test_lock_order.py` :: `test_b5_finalizing_profile_completion_takes_the_season_row_and_conforms`; `test_lock_order.py` :: `test_b5_critic_completion_that_finalizes_inline_conforms_with_no_lo1_or_lo5_event`; `test_lock_order.py` :: `test_b5_scoped_bible_round_chain_conforms_with_no_lo1_or_lo5_event`; `test_lock_order.py` :: `test_b5_revise_decision_chain_conforms_with_no_lo1_or_lo5_event`; `test_lock_order.py` :: `test_b5_story_lock_approve_chain_conforms_with_no_lo1_or_lo5_event`; `test_lock_order.py` :: `test_b5_story_lock_reopen_chain_conforms_with_no_lo1_or_lo5_event` |

B-T6's two clauses B5 does NOT re-prove: **f** — runtime band, recap and CTA limits (`test_b4_end_to_end.py` :: `test_b_t6_every_clause_is_mapped_to_a_named_test_with_the_split_pinned`); **g** — the episode critic default-off (`test_b4_end_to_end.py` :: `test_b_t6_every_clause_is_mapped_to_a_named_test_with_the_split_pinned`).


### The B-T6 re-proof map — what B5 re-proves and what it does not

| B-T6 clause | B5's step | Where |
|---|---|---|
| a. a crash mid-call resumes by `logical_call_id`, no second model call | the critic call; the revision call | `test_story_v3_season_critic.py` :: `test_a_mid_call_crash_is_resumed_by_logical_call_id_with_one_accept`, `test_a_recovered_handler_re_renders_the_frozen_bytes`, `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_revise_round.py` :: `test_death_at_the_scoped_bible_commit_boundary_replays_the_settled_output_once`; `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls[season-critic\|bible-revision]` |
| b. invalid output → a new attempt | the critic call (an unknown target IS invalid output); the revision call | `test_an_invalid_critic_output_is_a_new_call_id_and_never_a_repair_round`, `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt`; `test_v3_revise_round.py` :: `test_an_invalid_revision_output_is_a_new_attempt` |
| c. `QUOTA_5H` → `WAITING_QUOTA` with `retry_at` | both calls | `test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards`; `test_v3_revise_round.py` :: `test_the_revision_call_parks_on_a_quota_or_provider_refusal[quota]` |
| d. provider-reason refusals → `WAITING_PROVIDER` (C-N16) | both calls | `test_a_provider_reason_deferral_in_phase_one_leaves_no_completion_write[gateway-unavailable\|rate-limited]`; the revision call's `[provider]` case |
| e. a stale fence result is quarantined | the critic's; the scoped bible completion's | `test_a_stale_critic_result_is_never_written_as_current`, `test_a_season_that_changed_while_the_call_was_in_flight_is_never_written_as_current`, `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`; `test_v3_revise_round.py` :: `test_a_stale_scoped_bible_result_writes_nothing_and_continues_nothing` |
| **f. runtime band, recap and CTA limits** | **B4 owns this clause — its episode limits; B5 re-proves nothing here** | B4's `test_b4_end_to_end.py` :: `test_b_t6_every_clause_is_mapped_to_a_named_test_with_the_split_pinned` |
| **g. the episode critic default-off (C-M14)** | **B4 owns this clause — the critic switch; not B5's** | the same B4 map test |
| h. every `FrozenLlmCall` carries a `prompt_ref` in `v3_llm_prompts` and re-renders byte-for-byte (OB-3) | an oracle over EVERY `story-v3-*` call kind of B2–B5, autouse in B5's eleven test modules, skipping none | `test_v3_season_critic_prompts.py` :: `test_each_render_reproduces_the_registered_prompt_byte_for_byte`, `test_each_revision_render_reproduces_the_registered_prompt_byte_for_byte`; `test_b5_end_to_end.py` :: `test_the_ob3_oracle_is_autouse_in_every_b5_test_module_and_skips_no_call_kind` (nine kinds; an unmapped kind fails by name) |
| i. two concurrent completions of the last members → exactly one continuation | the promote fan-in; the repair chain; the Revise chain | `test_v3_season_join.py` :: `test_two_concurrent_last_promote_completions_finalize_exactly_once`, `test_two_concurrent_completions_of_the_last_two_members_enqueue_exactly_one_critic_job`, `test_a_late_member_of_a_side_by_side_round_never_produces_a_second_terminal[ascending\|descending]` |
| j. process death at the commit boundary leaves no half-finished join | the critic completion; the finalizing profile completion; mid-chain | `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_season_join.py` :: `test_death_after_the_join_replays_and_finalizes_exactly_once`; `test_v3_revise_round.py` :: `test_death_mid_chain_resumes_the_round`, `test_death_at_the_scoped_bible_commit_boundary_replays_the_settled_output_once` |
| k. a failed or cancelled sibling never satisfies the join | a profile; a re-plan; the scoped bible job | `test_v3_season_join.py` :: `test_a_failed_or_stale_cancelled_profile_sibling_never_satisfies_the_join[failed\|cancelled]`, `test_a_failed_or_cancelled_required_member_blocks_the_join[failed\|cancelled]`; `test_v3_revise_round.py` :: `test_a_failed_member_blocks_the_chain_and_its_retry_resumes_it`, `test_a_cancelled_member_blocks_the_chain_and_has_no_retry` |
| l. a handler returning `CompletedInTransaction` is never finished twice | the critic through the real runtime; the scoped bible completion | `test_the_happy_path_writes_one_season_report_and_completes_in_tx`; `test_v3_revise_round.py` :: `test_a_completed_scoped_bible_job_is_never_finished_twice` |
| m. the lock tracer records the chain with no LO-1/LO-5 event (OB-1) | the critic completion (that continues, and that finalizes inline), the finalizing profile completion, the scoped bible round, the Revise decision, the Approve, the reopen | `test_lock_order.py` :: `test_b5_critic_completion_chain_conforms_with_no_lo1_or_lo5_event` (+ its negative control `test_the_season_row_locked_after_the_job_row_is_an_lo1_inversion`), `test_b5_finalizing_profile_completion_takes_the_season_row_and_conforms`, `test_b5_a_profile_completion_that_is_not_the_last_member_takes_no_seasons_row`, `test_b5_critic_completion_that_finalizes_inline_conforms_with_no_lo1_or_lo5_event`, `test_b5_scoped_bible_round_chain_conforms_with_no_lo1_or_lo5_event`, `test_b5_revise_decision_chain_conforms_with_no_lo1_or_lo5_event`, `test_b5_story_lock_approve_chain_conforms_with_no_lo1_or_lo5_event` (+ W3's control `test_an_existing_episode_track_locked_after_the_season_row_is_an_lo1_inversion`), `test_b5_story_lock_reopen_chain_conforms_with_no_lo1_or_lo5_event` |

## The STORY LOCK transaction — S1–S5

Every decision below runs through A1's REAL decision transaction (the service, or the staging app's route in the end-to-end
file). "Mutation" is the L27 check: the guard reverted ALONE on a copy, and the test that went red.

| # | The check | The tests (`X/integration/v3/test_v3_story_lock_decisions.py::` unless named) | Mutation check |
|---|---|---|---|
| **S1** | **All-or-nothing on any failure** — episodes, `episode_tracks`, the accounts, the binding rows, the planning edge, the provenance row and the job enqueue commit together or not at all | `test_each_fault_point_rolls_back_everything[episodes\|attach\|bindings\|cd7]` — at each of the four points the counts of `episodes`, `episode_tracks`, child `budget_accounts`, `v3_episode_story_bindings` and `jobs` are unchanged, the approvals (`approval_events`, `season_revision_notes`), the activation events and the lock-approval provenance are unchanged, the activation is still OPEN and both revisions unchanged; `test_a_refused_attach_rolls_the_decision_back` (the committed-setup bound); `test_a_count_vs_binding_mismatch_is_refused_through_the_decision_service`; `test_a_revise_with_an_untargeted_note_is_refused_whole`; `test_an_extension_scoped_activation_is_refused_before_any_write`; `test_a_fence_one_ahead_needs_this_decisions_own_context`; `test_v3_tier_revalidation.py` :: `test_a_demotion_to_extra_is_refused_and_the_decision_rolls_back`; end to end: `test_b5_end_to_end.py` :: `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes` | P8 m5 (the provenance row not written → `Conflict: the STORY LOCK Approve has no lock-approval provenance row`); P9 m1–m4 (the fence one ahead: a forged context, another scope's, no context, two ahead — each refused); P13 m2 (the binding rows dropped → `(24, 24, 0)`) |
| **S2** | **Idempotent Approve and Revise** — a replay returns the stored response and writes nothing; a reused key with other parameters is `IdempotencyConflict`; a second decision on the closed activation is `GateNotReady` | `test_a_replayed_approve_writes_nothing`; `test_a_reused_key_with_other_parameters_conflicts`; `test_a_second_approve_is_refused`; `test_two_concurrent_approves_record_exactly_one`; the Revise replay — `test_v3_tier_revalidation.py` :: `test_a_tier_only_revise_applies_its_update_in_the_decision_transaction` (its S2 half: the same command again returns the stored body, the snapshot unchanged); the reopen replay — `test_v3_reopen_gate.py` :: `test_reopen_at_story_lock_opens_a_fresh_activation_over_the_recomputed_binding`; a Retry double-click — `test_story_v3_season_critic.py` :: `test_a_repeated_retry_creates_one_replacement` | — (the idempotency machinery is A1's and A3's, proved there; L27's list does not name S2) |
| **S3** | **An open CRITICAL disables Approve while Revise and Reject stay usable** — the blockers sit at the start of the Approve callback; `conditions()` returns nothing | `test_an_open_critical_disables_approve_only[llm\|preview\|promoted_speaker]` — the first is an LLM CRITICAL, the second an impact preview, the third the CRITICAL finalization's post-promotion re-validation first reported (B-T8 e); on the same activation Revise and Reject both succeed; `test_v3_tier_revalidation.py` :: `test_with_an_open_critical_a_revise_succeeds_where_approve_is_refused` | P8 m1 (the CRITICAL blocker off → the three `open_critical` cases red) |
| **S4** | **Stale-revision refusal** — an older `revision`, an older `content_revision` or an older binding is refused with nothing written | `test_a_stale_decision_is_refused[revision\|content_revision\|binding]`; on a closed or changed activation `GateNotReady` (`test_a_second_approve_is_refused`; `test_v3_reopen_gate.py` :: `test_reopen_at_story_lock_runs_its_lifecycle_guards`, its `STALE_REVISION` step) | P8 m10 (A1's `content_revision` comparison off → the `content_revision` case); P8 m11 (A1's `revision` comparison off → the `revision` case) |
| **S5** | **Owner scope on `reopen_v3_gate`** — a foreign season answers `404` like a missing one, before any track lock; a stranger's Approve, Revise or read likewise | `test_v3_reopen_gate.py` :: `test_reopen_at_story_lock_refuses_a_foreign_owner_before_any_track_lock` (and the same owner succeeds); `test_a_foreign_owner_is_answered_not_found`; `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` (a stranger's read is `404`) | P8 m9 (reopen's owner probe no longer checks ownership → `test_v3_reopen_gate.py -k foreign_owner`, B5's case AND B2's own); P12 m1 (the read model's owner probe → the stranger's GET answered `200`) |

Two more guards the brief's L27 names, outside S1–S5: the **`#4` predicate** (P7 m1 — `#4` taken by every profile completion →
`test_b5_a_profile_completion_that_is_not_the_last_member_takes_no_seasons_row` and B3's own case red; P7 m2 — `#4` never taken →
`test_b5_finalizing_profile_completion_takes_the_season_row_and_conforms`) and the **demotion refusal** (P10 m1 →
`test_a_demotion_to_extra_is_refused_and_the_decision_rolls_back`).

## The B5-5 boundary and the repair membership as built

**The B5-5 boundary** (`X/integration/v3/test_story_v3_season_critic.py`): the critic's phase 1 — the read phase and one
`LlmStep.ensure` — runs OUTSIDE any completion transaction, so a wait, a defer or a lease loss there leaves **no
completion-transaction write** (no findings version, no `track.advanced`, no `gate.opened`, no enqueue); phase 2, the D5
completion (`#2a` → the fence → `#4` → `#5` via `finish_in` → the report), runs only on a valid completion.
- **A wait** — `test_the_happy_path_writes_one_season_report_and_completes_in_tx`: the claim submits the call and the job parks
  (`WaitExternal`) with nothing written; the polls settle the lane's own mock; then one report, `COMPLETED_IN_TX`, one `job.succeeded`.
- **A defer** — `test_a_provider_reason_deferral_in_phase_one_leaves_no_completion_write[gateway-unavailable|rate-limited]`
  (`WAITING_PROVIDER`, nothing written, the SAME call id completing afterwards) and
  `test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards` (`WAITING_QUOTA` with `retry_at`).
- **A lease loss** — `test_a_lease_loss_in_phase_one_leaves_no_completion_write` (`LlmLeaseLost`, nothing frozen).
- **Malformed output never spends the repair budget** — `test_an_invalid_critic_output_is_a_new_call_id_and_never_a_repair_round`
  (a new `logical_call_id` per attempt; the 24 plan jobs stay the initial round's, no carrier) and the ladder:
  `test_a_failed_critic_shows_blocked_failed` (three invalid attempts → `FAILED` → `BLOCKED (failed)` through `planning_waits`).

**The repair membership** (OR-4 A — the critique's ceiling reading; pure half in `test_v3_season_rules.py`, the chain in
`test_v3_season_join.py`): at most 2 automatic rounds, each at most 6 episodes.
- **The range is a ceiling.** The cap-bounded range from the earliest named episode, `e..min(e+5, N)`
  (`season_rules.authorized_range`), is persisted — on the first member's carrier and in the critic job's own typed result —
  BEFORE any re-plan: `test_a_pack_naming_critical_starts_one_repair_round_whose_range_is_a_ceiling`.
- **The ONE join decides.** At each member's completion, under the held scope lock, the join runs closure revalidation on the
  next eligible episode; it is required only as an INVALIDATED DEPENDENT (`season_rules.next_repair_member` →
  `RepairDecision(member | critic | over_cap)`): `test_the_repair_range_is_a_ceiling_of_six_and_the_chain_stops_at_a_survivor_the_finale_or_the_cap`;
  the chain — `test_each_invalidated_dependent_replans_in_order_until_a_survivor_ends_the_chain` (episode 5 SURVIVES after
  episode 4's re-plan and is never enqueued), and the first case above (a survivor ends it with exactly one critic continuation).
- **Six and seven.** `test_six_affected_episodes_replan_and_the_seventh_is_previewed` (B-T7 e) and
  `test_the_seventh_member_is_the_impact_preview_in_a_pinned_grammar` (the pinned grammar): the seventh would-be member is ONE
  CRITICAL whose evidence is read back by `impact_preview_episodes`; it is persisted, never logged
  (`test_the_impact_preview_is_persisted` — with the completing member's completion and on the terminal critic's carrier), it
  blocks Approve, and the flow continues to finalization with the gate open.
- **The counters key on persisted rounds, never an in-memory count** — `test_the_repair_counters_key_on_persisted_rounds` (the
  scope's `story_v3.season_critic` rows by round) and `test_a_retry_never_resets_the_repair_counters`.
- **A `human-revise` round regenerates exactly the noted units and only reports invalid dependents** —
  `test_a_human_revise_round_never_expands`; `test_v3_revise_round.py` :: `test_a_revise_on_episode_k_regenerates_only_k`,
  `test_an_invalid_dependent_is_reported_not_regenerated_and_blocks_approve_until_revised`.
- **The join's own rules** — `test_a_failed_or_cancelled_required_member_blocks_the_join[failed|cancelled]` (a FAILED re-plan
  blocks the round and its Retry resumes it from that member; a CANCELLED one blocks it too and has no Retry path),
  `test_a_late_member_of_a_side_by_side_round_never_produces_a_second_terminal` (pending-ruling item 16),
  `test_two_concurrent_completions_of_the_last_two_members_enqueue_exactly_one_critic_job`,
  `test_a_completed_member_is_never_replanned_by_replay`; the blast radius on the read model —
  `test_v3_story_lock_view.py` :: `test_during_a_repair_round_the_payload_shows_the_blast_radius`.
- **Invalid LLM output is a content attempt, never a repair round** — the B5-5 boundary above.

## The lessons table — L1–L34

Each lesson from B2's, B3's and B4's reviews as a requirement on B5's OWN surfaces, with the test that proves it (all under
`X/integration/v3/` unless named). B2's, B3's and B4's own code paths are not fixed here — their open items are cards.

| # | Source | B5's requirement | The test |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | B5 adds ONE route (the read model) and one command surface (the reopen at a second gate); the route rides `build_v3_story_router`, served wherever `services.story_v3` is | `unit/api/test_serve_entries.py` :: `test_the_staging_apps_route_set_is_exactly_b2s` (54 routes, 23 V3); `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields`; `test_b5_end_to_end.py` :: `test_the_whole_path_runs_end_to_end_through_the_staging_apps_own_calls` |
| L2 | B2 review `handlers.py:648`; fix2 F1; B3 review `handlers.py:681` — calls never settled; a restarted worker could not poll | The lane gateway settles EVERY B5 call kind with that kind's mock (`build_story_gateway(db)` is the one builder; the composed reconciler shares it); the result is a pure function of the persisted frozen request, so a worker built from nothing polls a call an earlier worker submitted, and a restart mid-repair continues to finalization | `test_v3_season_critic_prompts.py` :: `test_the_lane_output_dispatch_answers_each_call_kind`; `test_story_v3_season_critic.py` :: `test_an_unscripted_call_completes_for_each_b5_kind[season-critic]` (the `promoted-profile` kind unscripted in the whole-path case; the revision kind unscripted in P11's scoped cases), `test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`; `test_b5_end_to_end.py` :: `test_a_worker_rebuilt_after_every_cycle_mid_repair_reaches_finalization` |
| L3 | B2 review `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice | Every B5 write path is idempotent under resubmission: an Approve or Revise replayed with the same key writes nothing; a Retry double-click creates ONE replacement; a recovered completion writes one report version, one demand list, one binding, one activation and one continuation; `register_b5_prompts` twice conflicts nothing | `test_v3_story_lock_decisions.py` :: `test_a_replayed_approve_writes_nothing`; `test_v3_tier_revalidation.py` :: `test_a_tier_only_revise_applies_its_update_in_the_decision_transaction` (its S2 half); `test_story_v3_season_critic.py` :: `test_a_repeated_retry_creates_one_replacement`; the crash tests' "exactly one" counts; `test_v3_season_critic_prompts.py` :: `test_registration_is_idempotent_owned_by_b5_and_immutable` |
| L4 | B2 review `core/jobs.py:1552` — Retry reused the failed generation's call ids | `story_v3.season_critic` binds a replacement factory in BOTH compositions that bind story factories; the real `retry_failed` yields fresh `logical_call_id`s, an unchanged `logical_work_id`, `replaces_job_id`, a preserved `causation_id`, the same pin — and the repair counters do not move | `test_story_v3_season_critic.py` :: `test_the_operators_retry_routes_through_the_critic_replacement_with_fresh_call_ids`, `test_both_compositions_bind_the_critic_replacement`, `test_a_retry_never_resets_the_repair_counters` |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | B5's completions call the shipped `finish_in`, never a copy, never a direct status write; the seam code is unedited except OR-1 A's authorized `enqueue` row (P9) | `test_story_v3_season_critic.py` :: `test_the_critic_completion_refuses_a_worker_that_lost_its_name_lock`; B3's `test_story_v3_bible.py` :: `test_the_bible_completion_refuses_a_worker_that_lost_its_name_lock` stays green unedited |
| L6 | B2 review `handlers.py:645` — no admission fence; a late stale result started another attempt | The completion fence refuses a stale critic, profile or scoped-bible result (nothing written, no continuation, no finalization); B5's handler rides the composed `story_step` with `admission=story_admission` | `test_story_v3_season_critic.py` :: `test_a_stale_critic_result_is_never_written_as_current`, `test_the_composed_story_step_fences_a_critic_repair_attempt_on_stale_content`; `test_v3_revise_round.py` :: `test_a_stale_scoped_bible_result_writes_nothing_and_continues_nothing` |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | The critic resolves the step input's PINNED version, never the code's current constant; a hash mismatch is `Conflict`; a missing pin is refused before any model call; every `FrozenLlmCall` in B5's tests passes the OB-3 oracle | `test_story_v3_season_critic.py` :: `test_the_handler_renders_the_pinned_prompt_and_refuses_a_tampered_pin`, `test_a_critic_job_without_a_prompt_pin_is_refused_before_any_model_call`; the autouse oracle (`test_b5_end_to_end.py` :: `test_the_ob3_oracle_is_autouse_in_every_b5_test_module_and_skips_no_call_kind`) |
| L8 | B2 review `handlers.py:661` — the critic's corpus was always `None`; B3 L8 | EVERY critic input is the real record: the frozen critic prompt carries each pack's outline from the sealed store, the current bible, the seam and the ledger; nothing renders as an empty block; an unresolvable input is refused, never guessed | `test_v3_season_critic_prompts.py` :: `test_the_critic_prompt_carries_every_episode_and_never_a_version_hash_or_record_id` (24 packs → 24 outlines), `test_the_render_refuses_an_empty_input_block`; `test_v3_season_rules.py` :: `test_findings_come_in_a_fixed_order_and_the_rules_are_pure` |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions rewrote markers inside inserted text | B5's renders substitute in ONE pass: an input containing `{{…}}` markers reaches the model verbatim | `test_v3_season_critic_prompts.py` :: `test_render_never_rewrites_markers_inside_inserted_text`, `test_the_revision_render_never_rewrites_markers_inside_inserted_text` |
| L10 | B2 review `test_story_v3_propose.py:489` (BLOCKING[test], a card) — the crash test had no settled LLM result | B5's crash tests drive the REAL handler until the model results are persisted and settled, THEN die at the boundary; recovery = lease expiry → requeue → a fresh claim replays the settled output with NO second model call and completes exactly once | `test_story_v3_season_critic.py` :: `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_season_join.py` :: `test_death_after_the_join_replays_and_finalizes_exactly_once`; `test_v3_revise_round.py` :: `test_death_mid_chain_resumes_the_round` |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | Applies to B5: the read route returns a typed model's dump (never hand-coerced JSON); B5's decisions and reopens go through the typed command models. **B2's `:239` site is a card** (the intake route's `command.get` reads), not fixed here | `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` (the dump round-trips through `StoryLockView`) |
| L12 | B2 fix2 F2; fix2 review `handlers.py:673` | A late result for superseded content is refused ONLY AFTER its call is polled and settled — on the critic call and the revision call (B4's P0.5 seam, as built) | `test_story_v3_season_critic.py` :: `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` |
| L13 | B2 fix2 F3; fix2 review `mocks.py:131` | A mock reads STRUCTURED fields, never the operator's free text: B5's mocks read only template-owned structure (`> ` value lines and their labels); a forged marker inside any note or pack text changes neither the dispatch nor a mock's reading | `test_v3_season_critic_prompts.py` :: `test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading`, `test_a_forged_marker_in_a_note_changes_no_dispatch_or_reading` |
| L14 | B2 fix2 F4; fix2 review `mocks.py:134`, `propose.py:159` | Validation compares SUBSTANCE, not ids or labels: the handler mints every demand id from keys and trusts no model-supplied id; an LLM finding's target must name a real episode, debt, character key or section; the impact preview lists episode numbers that exist | `test_v3_demand_list.py` :: `test_every_id_is_the_minters_the_list_is_pure_and_in_a_fixed_order`; `test_story_v3_season_critic.py` :: `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt`; `test_v3_season_rules.py` :: `test_the_seventh_member_is_the_impact_preview_in_a_pinned_grammar` |
| L15 | B2 fix2 F5; fix2 review `propose.py:198` | NO operator note or input is ever dropped silently: every Revise note reaches the prompt of the unit it targets; a Revise with any note that names no target is refused whole (the untargeted note of a mixed command included); an output field the handler would drop is refused; the impact preview is persisted, not logged | `test_v3_revise_round.py` :: `test_the_note_reaches_only_its_episodes_prompt`, `test_an_invalid_revision_output_is_a_new_attempt` (a section no note named is refused); `test_v3_story_lock_decisions.py` :: `test_a_revise_with_an_untargeted_note_is_refused_whole`; `test_v3_season_join.py` :: `test_the_impact_preview_is_persisted` |
| L16 | B2 fix2 F6 | ONE prompt pin plus one logical call id always renders the same bytes: B5's renders are pure functions of stored content — no clock-, version- or record-id-derived value enters a prompt; the oracle re-renders every frozen call | `test_v3_season_critic_prompts.py` :: `test_each_render_reproduces_the_registered_prompt_byte_for_byte`, `test_each_revision_render_reproduces_the_registered_prompt_byte_for_byte`, `test_the_critic_prompt_carries_every_episode_and_never_a_version_hash_or_record_id`; `test_story_v3_season_critic.py` :: `test_a_recovered_handler_re_renders_the_frozen_bytes` |
| L17 | B3 review `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | B5's prompts are registered at ALL THREE compositions (B3's, B4's and B5's call sites each verified by grep at the base), so a world built from nothing resolves them before any enqueue pins them | `test_v3_season_critic_prompts.py` :: `test_each_composition_registers_the_b5_prompts[staging\|api\|production]`, `test_every_call_site_of_b4s_registration_registers_b5s_too` |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | B5's call kinds are covered by the reconciler cases — the twins of B3's own case, one per B5 call kind | `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls[season-critic\|bible-revision]` |
| L19 | B3 review `tiers.py:222` — duplicate keys, a key shared by an extra and a principal | B5's key → demand, tier and target resolution refuses an ambiguous key with a named error BEFORE any critic pass or any document is written; it never resolves by position | `test_v3_demand_list.py` :: `test_a_colliding_key_is_a_named_error_before_the_models`; `test_v3_tier_revalidation.py` :: `test_a_key_that_is_both_a_character_and_an_extras_role_is_refused` |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | B5's joins key on the PERSISTED round — the cause and the member ledger — never on the planning state; the finalization advance keys on "no `story-lock` document yet" AND the state; the repair counters key on persisted rounds | `test_v3_season_join.py` :: `test_a_scoped_round_stops_at_its_last_member[BIBLE\|PLANNED]`, `test_the_repair_counters_key_on_persisted_rounds`; `test_v3_story_lock_binding.py` :: `test_the_advance_matrix` |
| L21 | B3 report findings 5 and 9 — random job order under the fake clock; `BLOCKED (failed)` needs a logical work id | B5's tests order jobs through `b3_support.jobs_in_enqueue_order`; every B5 enqueue carries its `logical_work_id`, so a failed critic shows `BLOCKED (failed)` | `test_story_v3_season_critic.py` :: `test_a_failed_critic_shows_blocked_failed`; `test_v3_story_lock_decisions.py` :: `test_the_cd7_job_carries_its_work_id` |
| L22 | B3's fix round and check | Read at Step 0: `chains/b3/FIX1_FINAL.md` — four BLOCKING findings on B3, each fixed (the source of L23–L28). **`chains/b3/CHECK.md` EXISTS at the base** (it did not at brief time; read in session 6): NO-GO on B3's fix round with three BLOCKING findings — fixed by B4's P0.6 carry-over BEFORE B5's base (`X/integration/v3/test_b3_carry_over.py`, five cases); their lessons on B5's surfaces are L32–L34 | — |
| L23 | B3 review `lock_gate.py:212` (fix 1) — prompts registered wherever the production app serves a route that renders them | `build_production_world` registers EVERY prompt a STORY LOCK decision or its enqueues pin — B3's two, B4's three (B4 had wired production itself at the base, so L23's conditional does not fire) and B5's two; the `StoryLockHandler` is registered in production's gate registry | `test_b5_end_to_end.py` :: `test_the_production_apps_story_lock_revise_pins_registered_prompts` (a registry with NO B5 row until the production build; mutation m1 red); `test_v3_season_critic_prompts.py` :: `test_each_composition_registers_the_b5_prompts[production]` |
| L24 | B3 review `handlers.py:681` (fix 2) — the scheduler's reconciler could not settle a call a dead worker left `SUBMITTED` | The composed reconciler settles every B5 LLM step from its frozen request — death after submit and before parking the critic job recovers as `DONE_SETTLED`, never `VANISHED_UNKNOWN` | `test_story_v3_season_critic.py` :: `test_death_after_submit_before_parking_recovers_through_the_composed_reconciler`; `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls` |
| L25 | B3 review `tiers.py:222` (fix 3) — duplicate keys rejected before a critic pass | In order: (a) the demand derivation names a duplicate `demand_id` or `(kind, logical key)` before B1's model does; (b) the binding's tier table holds each key once; (c) `apply_tier_update` refuses a key that is both a character and an extras role; (d) a Revise's duplicate `note_key`s are refused before A1's recorder inserts, and the same unit named by two notes produces ONE regeneration | `test_v3_demand_list.py` :: `test_a_colliding_key_is_a_named_error_before_the_models`; `test_v3_story_lock_binding.py` :: `test_the_tier_table_is_the_derived_projection`; `test_v3_tier_revalidation.py` :: `test_a_key_that_is_both_a_character_and_an_extras_role_is_refused`, `test_two_notes_on_one_episode_replan_once`; `test_v3_story_lock_decisions.py` :: `test_duplicate_note_keys_are_refused_before_anything_commits` |
| L26 | B3 review `bible.py:799` (fix 4) — an advance keyed on the track state alone | EVERY B5 advance checks the round as well as the track state: `BIBLE → PLANNED` only when no `story-lock` document exists AND the track reads `BIBLE`; a re-finalization never advances whatever the track reads; a later-round completion on a still-`BIBLE` track finalizes; a scope that already has a binding never advances again | `test_v3_story_lock_binding.py` :: `test_the_advance_matrix` (four cases) |
| L27 | B3's fix round — the mutation-check discipline | Each guard B5 added is reverted ALONE on a copy and its test goes red — every package's "Mutation checks" table (P3 9, P4 9, P5 5, P6 4, P7 9, P8 11, P9 4, P10 5, P11 3, P12 7, P13 6), including the five the brief names: the CRITICAL blocker (P8 m1), the stale-revision refusal (P8 m10, m11), the `#4` predicate (P7 m1, m2), the demotion refusal (P10 m1), the owner probe (P8 m9, P12 m1) | the tables in each package's section |
| L28 | B3's fix round — three test-authoring traps on the production app | Mirrored in B5's production case: an https `TestClient` (`base_url="https://testserver"`), the season's OWN owner signed in (the one who submitted the intake), and an unseeded registry shaped inside a `pytest.MonkeyPatch.context()` that no-ops B5's registration, closed before the composition under test is built | `test_b5_end_to_end.py` :: `test_the_production_apps_story_lock_revise_pins_registered_prompts` |
| L29 | B4's check `plan_episode.py:409` — work started after its own switch was off; a connection failure left a frozen invocation `NOT_FOUND` | On B5's surfaces (B5 has no switch): a fenced critic job never begins a model call (the composed step's admission fence), and a call a dead worker left behind is never `NOT_FOUND`/vanished — the reconciler reconstructs it | `test_story_v3_season_critic.py` :: `test_the_composed_story_step_fences_a_critic_repair_attempt_on_stale_content`, `test_death_after_submit_before_parking_recovers_through_the_composed_reconciler`; `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls` |
| L30 | B4's check `episode_critic.py:367` — a whitespace-only line and what the critic did with it | On B5's critic call a finding's whitespace-only `evidence`, `rule_id` or target `ref` is never a stored finding: the evidence is refused BY NAME ("a finding carries its evidence"), a blank target names no record, and the rule id is normalized before it is persisted | `test_story_v3_season_critic.py` :: `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt` (its blank-evidence and blank-ref cases; the `llm-` prefix on the normalized id) |
| L31 | B4's check `propose.py:178` — two identical bodies passed as distinct on a title ordinal | **Does not apply to B5's surfaces, by construction**: B5 compares no title — the binding is a hash of the member preimage and the demand list mints every id from logical keys; nothing ordinal-derived distinguishes two B5 records. The nearest B5 proof is the binding's sensitivity table | `test_v3_story_lock_binding.py` :: `test_binding_sha256_is_sensitive_to_each_member_and_to_nothing_else` |

| L32 | B3's check `world.py:407` — a result the scheduler recovered was labelled `LIVE_PROVIDER`; the worker labels the same offline call `FAKE_SYNTHETIC`, so a restart changed the persisted provenance | On B5's own calls: a call the SCHEDULER recovers carries the gateway's label — the same `FAKE_SYNTHETIC` the worker writes for the same offline call | `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls[season-critic\|bible-revision]` (its provenance assertion) |
| L33 | B3's check `handlers.py:131` — a frozen request was treated as proof of submission, so a call that died before `accept` could be settled from a fabricated `DONE` | The seam that fixes it (the gateway's RECORDED accept) is B4's P0.6 and every B5 handler runs through it — the composed `story_step`; B5 adds no second mechanism. B5's reconciler twins cover the after-accept window (a call the gateway accepted is `DONE_SETTLED`, never vanished); the died-before-accept window is B4's own carry-over case | `test_b5_end_to_end.py` :: `test_the_reconciler_reconstructs_b5_calls[season-critic\|bible-revision]`; `test_b3_carry_over.py` :: `test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result` (B4's) |
| L34 | B3's check `bible_critic.py:539` — an approved proposal could use `market-crowd` as a character key, colliding with the offline generator's fixed extras key | On B5's surfaces a colliding key is a NAMED refusal before any critic pass or any document is written — never resolved by position | `test_v3_demand_list.py` :: `test_a_colliding_key_is_a_named_error_before_the_models`; `test_v3_tier_revalidation.py` :: `test_a_key_that_is_both_a_character_and_an_extras_role_is_refused`; B4's `test_b3_carry_over.py` :: `test_a_valid_approved_proposal_never_collides_with_the_offline_generators_extras_key` |

The anchors in "Source" are the reviews' own, at the heads they reviewed (`5986b2e` for B2's review, `888e25c` for B3's,
`8ebf1c8` and `73cd50e` for B4's review and check) — they locate the finding, not this base.

## The lock-approval provenance chain (B5R2-4)

- **The table** — `v3_lock_approval_provenance` (migration `0084`, P1): one row per approval, `activation_id` UNIQUE, the
  `approval_event_id`, the approved binding document's `(record_id, version, content_sha256)` and its `binding_sha256`;
  append-only (UPDATE/DELETE refused), TRUNCATE refused, `version` an `integer` with the integer-number trigger.
- **The write** — `S/story_v3/finalization.py:612` `record_lock_approval(tx, *, activation_id, approval_event_id, binding,
  binding_sha256)`: the table's ONE writer, called by the STORY LOCK Approve callback (`story_lock.py::_approve`) under the
  `#2a` row it already holds, BEFORE A1's single revision writer bumps the fence; it is the third fault point's subject
  (`fault="provenance"`). Nothing else inserts into the table.
- **The resolver** — `S/story_v3/finalization.py:642` `resolve_approved_story_lock(tx, store, *, scope, approval_event_id)`:
  approval event → its activation → the provenance row → the EXACT binding document (read back and verified against its seal;
  `binding_sha256` is checked against the document's own). It never builds the address from the track's CURRENT
  `content_revision` — after an Approve that fence has moved and names no document.
- **The same-fence case** — `X/integration/v3/test_v3_story_lock_binding.py` :: `test_the_resolver_answers_the_exact_approved_binding_across_same_fence_versions`:
  finalization (v1, activation A) → a Revise closes A (the scope revision only) → the round → a re-finalization (v2 UNDER THE
  SAME FENCE, activation B) → an Approve on B, written in A1's order (the recorder → the provenance row → the bump): the
  resolver answers exactly what was approved — record, version 2, seal, hash, activation B. A REVISE is `NotFound`, an unknown
  event too, another scope's too; an Approve recorded WITHOUT its provenance row is a named `Conflict`.
- **Through the real decision** — `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction`
  (the row carries the exact document triple and the activation's hash) and the fault points
  `test_each_fault_point_rolls_back_everything[…]` (the table unchanged after every injected fault).
- **Mutation checks** — P5 m3 (the resolver reading the track's current fence → red) and P8 m5 (the row not written → the
  Approve refuses with `Conflict`).
- **C's side** — `phase-C-spec.md` §2.2's `cast_lock_hash` preimage reads `story-lock:<content_revision>`: the address C
  must take from the resolver's answer (the approved binding's own triple), never from the scope's current fence.
- **The read is lock-free and untraced**: the resolver's plain SELECT takes no lock and the tracer ranks explicit `FOR …`
  statements only, so the table emits no tracer event — "LOCK-ORDER proposals" below.

## The twenty-six facts at the base — how each was handled

| # | The fact | The handling (and where it is proved) |
|---|---|---|
| 1 | B4 enqueues the critic UNPINNED; `SeasonCriticStepInput` carries no pin | P2: `SeasonCriticStepInput.prompt_ref` (optional), stamped at B4's one terminal-continuation site (`episode_join._enqueue_season_critic`, the listed row); the handler refuses a missing pin before any model call; B4's two absence pins flipped. `test_v3_season_critic_prompts.py` :: `test_b4s_terminal_continuation_carries_the_pin`, `test_a_step_input_without_a_pin_still_validates`; `test_story_v3_season_critic.py` :: `test_a_critic_job_without_a_prompt_pin_is_refused_before_any_model_call` |
| 2 | `CriticReportV3` has no round fields (OR-2) | **RULED A**: the round facts persist in the JOB ROWS of the same completion transaction — the critic's own input and each re-plan's carrier — and in the completing job's typed result (`continuation`, `repair_decision`); the impact preview is ONE CRITICAL in the pinned grammar. `test_v3_season_join.py` :: `test_a_pack_naming_critical_starts_one_repair_round_whose_range_is_a_ceiling`, `test_the_impact_preview_is_persisted`; `test_v3_season_rules.py` :: `test_the_seventh_member_is_the_impact_preview_in_a_pinned_grammar` |
| 3 | Four of B-T7's nine defects can never reach the store; the store is no oracle; keep it unchanged | P3: each fires in the PURE critic on a `model_construct`ed pack (the only use of `model_construct`) AND each raw candidate is refused BY NAME at B4's validated planning boundary with no new pack row; the other five through scenario-built pack versions; `S/story_v3/store.py` is byte-identical to the base. `test_v3_season_rules.py` :: `test_each_model_refused_defect_fires_in_the_pure_critic`, `test_each_model_refused_defects_raw_candidate_is_refused_by_name_at_the_planning_boundary` (finding 3: through the real handler the named refusal follows the translation call) |
| 4 | A1's recorder validates note targets before the callback | P8: `binding()` returns one unit per target a Revise may name (`story_lock.unit_index` — every pack, every free-text section, the seam, every effective tier key); P12's `binding_units` are built from that one source. `test_v3_story_lock_decisions.py` :: `test_approve_creates_the_episodes_the_bindings_and_the_lock_in_one_transaction`; `test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` (a foreign target refused, nothing moves) |
| 5 | The callback runs BEFORE the bump; tracked enqueues are fenced at equality (OR-1) | **RULED A**, P9: `JobService.enqueue` admits a fence exactly one ahead only through the LIVE lock-APPROVE decision's own context (`LockApproval`, `_prove_lock_approval`, proved against the transaction's own rows); A1 hands the callback that context at step 8. The CD7 job is keyed and fenced at the POST-bump revision. `test_the_cd7_job_is_fenced_at_the_post_approve_revision_and_reaches_its_handler`, `test_a_fence_one_ahead_needs_this_decisions_own_context`; A1's and A3's suites green UNEDITED (670) |
| 6 | `create_v3_episodes_in` has no production caller; its two inputs must be independent | P8: `count` = the LOCK authority's episode count; `binding_count` = the size of the exact bound pack set, recomputed in the callback — never one variable twice; the bound packs' episode numbers are verified to be exactly `1..N` before any episode; the helper's DEFAULT caps (pending-ruling item 2). `test_approve_creates_the_episodes_…`, `test_a_count_vs_binding_mismatch_is_refused_through_the_decision_service` (the deviation: through the real service `binding()` refuses it first), `test_a_refused_attach_rolls_the_decision_back` |
| 7 | The promote_profile completion takes no `#4`; the one that may finalize takes it before `#5` | P7: a plain read of the round's other members under the held `#2a` row decides "may finalize" before any job lock; the authoritative join read after `finish_in` re-evaluates; a non-last member keeps B3's shape. `test_lock_order.py` :: `test_b5_finalizing_profile_completion_takes_the_season_row_and_conforms`, `test_b5_a_profile_completion_that_is_not_the_last_member_takes_no_seasons_row`; `test_v3_season_join.py` :: `test_a_profile_completion_that_is_not_the_last_member_finalizes_nothing`; B3's `:3312` case green unedited |
| 8 | A later `story_v3.bible` round carries no note (OR-3, OR-5) | **Both RULED A**: P2 registered `story_v3.bible_revision` v1; P10 put the revision carrier on `PlanEpisodeStepInput` and the notes in the architect prompt; P11 built the scoped `story_v3.bible` round (`bible_revision.py`; `BibleStepInput.revision_prompt_ref` + the carrier). A job WITHOUT the carrier keeps B3's and B4's behaviour exactly. `test_v3_revise_round.py` :: `test_one_bible_section_revise_regenerates_only_the_noted_section`, `test_one_seam_revise_replaces_the_seam_and_keeps_the_bible_content`, `test_the_note_reaches_only_its_episodes_prompt`; `test_story_v3_bible.py:933` green unedited |
| 9 | A plan round is per episode; the plan key carries the bible version | No second formula: every later-round producer goes through B4's own helpers (`season_join.enqueue_repair_member` → `episode_join._enqueue_member`; `revise_round.enqueue_first_member` / `enqueue_scoped_bible`; `revise_round.next_bible_round`). `test_a_pack_naming_critical_starts_one_repair_round_whose_range_is_a_ceiling` (the key at round 2), `test_a_revise_on_episode_k_regenerates_only_k` |
| 10 | B2's reopen is LOCK-specific at three lines and takes the track lock before its owner probe | P8: the guards are gate-aware, the effect asks the registry for the gate's handler, and the plain-read owner probe moved ABOVE the track lock (the order A1's `decide` uses). `test_v3_reopen_gate.py` :: `test_reopen_at_story_lock_opens_a_fresh_activation_over_the_recomputed_binding`, `test_reopen_at_story_lock_runs_its_lifecycle_guards`, `test_reopen_at_story_lock_refuses_a_foreign_owner_before_any_track_lock`; `test_b5_end_to_end.py` :: `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes` |
| 11 | There are three compositions, not two | The handler registration and the prompt registration run in all three (`world.py`, `api/compose.py`, `pipeline/production.py`). The production composition composes no `StoryV3Service` — recorded, not fixed (findings 6 and 14); the read route therefore rides the story router in two compositions. `test_v3_season_critic_prompts.py` :: `test_each_composition_registers_the_b5_prompts[staging\|api\|production]`, `test_every_call_site_of_b4s_registration_registers_b5s_too`; `test_b5_end_to_end.py` :: `test_the_production_apps_story_lock_revise_pins_registered_prompts` |
| 12 | A5's `_TAB_STAGE_JOBS` names V1/V2 job types only | B6's row — recorded (finding 7). The read model carries `episode_count` and each episode's `version_status` so B6 needs no B5 code. `test_before_planning_completes_the_payload_shows_the_episodes_so_far` |
| 13 | The lane gateway answers by line 1; `build_story_gateway(db)` is the one builder | P2: each B5 prompt opens with its own call marker; `_DISPATCH` gained B5's two entries; B2's, B3's and B4's kinds behave as before. `test_the_lane_output_dispatch_answers_each_call_kind`, `test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading`; the whole-path case pins one gateway object across the lane's handlers |
| 14 | `retry_failed` without a bound factory re-enqueues the failed input; counters must come from persisted rounds | P6: the critic's replacement factory is bound in both compositions (`season_critic.bind_critic_replacement`); the repair budget is derived from the scope's persisted `story_v3.season_critic` rows BY ROUND. `test_the_operators_retry_routes_through_the_critic_replacement_with_fresh_call_ids`, `test_both_compositions_bind_the_critic_replacement`, `test_a_retry_never_resets_the_repair_counters`; `test_v3_season_join.py` :: `test_the_repair_counters_key_on_persisted_rounds` |
| 15 | The runtime turns handler exceptions into `Failed`; the commit-boundary probes never run through `run_cycle` | P6, P7, P11, P13: `fault="before-commit"` raises B2's `FaultInjected` as the last statement inside the transaction (test-only); each crash case calls the fault-enabled REAL handler on a claimed context. `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`, `test_death_after_the_join_replays_and_finalizes_exactly_once`, `test_death_at_the_scoped_bible_commit_boundary_replays_the_settled_output_once`, `test_death_mid_chain_resumes_the_round` |
| 16 | `open_gate` is idempotent under the track lock; `advance_planning` bumps `revision` itself | P5: finalization calls the advance FIRST (`BIBLE → PLANNED`, the initial finalization only), then `open_gate` — the activation carries the post-transition revisions with no extra write. `test_the_initial_finalization_commits_the_edge_the_documents_and_the_activation`, `test_the_advance_matrix` |
| 17 | `open_gate`'s admission needs resolved leases and zero live GPU exposure | Relied on, as the brief states for the offline world. No case forces a `GateNotReady` at finalization (the offline world never carries GPU exposure): the exception would leave the completion transaction and the runtime would record the job `FAILED` — nothing half-written. Not proved by a case of its own; said here |
| 18 | A frozen `logical_call_id` re-frozen with different bytes is refused; no clock-, version- or record-id-derived value enters a prompt | P2: the critic prompt renders content keyed by EPISODE NUMBER; P6: a season that changed while the call was in flight is never written as current (the first refusal is A0's idempotency rule — pending-ruling item 14 — and behind it B5's standing check). `test_the_critic_prompt_carries_every_episode_and_never_a_version_hash_or_record_id`, `test_a_recovered_handler_re_renders_the_frozen_bytes`, `test_a_season_that_changed_while_the_call_was_in_flight_is_never_written_as_current` |
| 19 | A FAILED job projects `BLOCKED (failed)` only with a `logical_work_id` | Every B5 enqueue carries its work id (`propose:<scope>`, `bible:<scope>`, `plan:<scope>:<n>`, `season-critic:<scope>`, `profile:<scope>:<key>`, `enter-casting:<scope>`). `test_a_failed_critic_shows_blocked_failed`, `test_the_cd7_job_carries_its_work_id` |
| 20 | Jobs enqueued without a clock advance share `created_at` | B5's tests order jobs through `b3_support.jobs_in_enqueue_order`, never by `(created_at, id)` |
| 21 | A1's pins name STORY_LOCK as handlerless and `BIBLE → PLANNED` unavailable | The listed rows, each NARROWER: `test_commands.py` (the A1V10 pins — `"BIBLE": "PLANNED"` added, the pair dropped from the unavailable set), `test_handler_availability.py` (`GATES` loses `STORY_LOCK`; the HTML-form case uses `CAST_LOCK`), `test_v3_reopen_gate.py` (the phase-not-shipped case moved to `CAST_LOCK`; the STORY LOCK cases added) |
| 22 | The route-set pins flip once | P12: 54 routes, 23 V3 (`test_serve_entries.py`); B4's end-to-end route pin reads the same constant — its V3 count 22 → 23 |
| 23 | The migration tests live in `tests/integration/persistence` | P1 owned it: the directory ran in P1 (169 passed) and runs again in the end-of-build sweep and in the chain's verify |
| 24 | The tracer ranks explicit `FOR …` statements only; do not add the provenance table to `L27_GUARDED_TABLES` | Not added: `X/lock_tracer.py` is byte-identical to the base; the proposal is under "LOCK-ORDER proposals" |
| 25 | B1's models refuse the duplicate keys B5 could create; the derivation must name the collision first | `test_v3_demand_list.py` :: `test_a_colliding_key_is_a_named_error_before_the_models`; `test_v3_tier_revalidation.py` :: `test_a_key_that_is_both_a_character_and_an_extras_role_is_refused`; `test_v3_story_lock_decisions.py` :: `test_duplicate_note_keys_are_refused_before_anything_commits` |
| 26 | The critic sees a whole season in one prompt; bound its size; an unknown target is an invalid attempt | P2 `[b5-4]`: what the prompt carries per pack and its bound; P6: every LLM target validated by name. `test_a_season_of_the_largest_outlines_renders_under_the_bound`, `test_the_critic_prompt_carries_every_episode_…`; `test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt` |

## Hand-off seam points for B6 and C

All lines are at `644c96f` (the head; the production code is `d3134df`'s — every commit after P12 is test-only); `S/` =
`microdrama/src/microdrama/`.

**For B6 — the routes**

| Route | State | Note |
|---|---|---|
| `GET /v3/seasons/{season_id}/story-lock` | **new (P12)** — `S/review/v3_api.py:311`, in `build_v3_story_router`; the service method `S/story_v3/commands.py:241` | JSON; human session; owner-scoped (a foreign, missing or trackless season → `404`). Served wherever `services.story_v3` is: `build_services` and the staging app. NOT in the production composition (finding 14) |
| `POST /v3/seasons/{season_id}/gates/{gate}/decision` | `S/review/v3_api.py:111` — answers for `STORY_LOCK` in all three compositions since P8 | B6 posts the typed `V3DecisionCommand`. **Every note carries at least one target**; a `TIER` note's `body` is the bare value `PRINCIPAL`, `SUPPORTING` or `EXTRA` (`S/story_v3/story_lock.py:99` `TIER_VALUES`; `parse_revise :176` is the validator) |
| `POST /ui/v3/seasons/{season_id}/gates/{gate}/decision` | `S/review/v3_api.py:142` — A1's minimal form: ONE note, NO targets | cannot express a STORY LOCK Revise (a target-less note is refused whole). B5 did not edit it; a form endpoint that carries targets is B6's route or a ruling |
| `POST /v3/seasons/{season_id}/gates/{gate}/reopen` | `S/review/v3_api.py:293` — admits `STORY_LOCK` since P8 (`commands.py:208`, the guards at `:264`) | the "Revise later" re-entry after a Reject: `{"expected_revision", "idempotency_key"}` → `202 REOPENED`; the HTML form twin is at `:320` |
| `POST /ui/v3/seasons/{season_id}/recovery/retry` | `S/review/v3_ui.py:506` — A5's, unchanged | the Retry for `BLOCKED (failed)`; the critic's replacement is bound |

**For B6 — the read model.** `S/story_v3/story_lock_view.py`: `StoryLockView :238`, `build_story_lock_view :687`,
`RoundView :223`, `BlastRadiusView :212`, `TIER_VALUES :32`; the pins are the note's `[b5-44]`–`[b5-52]`. Every field:

| Field | Type (as dumped) | What it carries |
|---|---|---|
| `season_id` | `uuid` | the planning scope |
| `planning_state` | `str` | `season_tracks.planning_state` |
| `revision` | `int` | the scope revision |
| `content_revision` | `int` | the scope's content fence |
| `episode_count` | `int?` | N — the LOCK authority's (nullable before the intake resolves it) |
| `handler_available` | `bool` | whether this composition registers the STORY LOCK handler |
| `activation` | `ActivationView?` | the open activation: `activation_id`, `binding_sha256`, `decision_revision`, `content_revision`, `opened_at` — or `null` |
| `decision` | `DecisionFields?` | the concurrency fields B6 copies into its `V3DecisionCommand` (`gate`, `activation_id`, `expected_revision`, `expected_content_revision`, `binding_sha256`) — or `null`; NOT a complete command |
| `binding_units` | `(EpisodePlanUnit|BibleSectionUnit|SeamUnit|TierUnit)[]` | the targets a Revise may name, by `kind` — `episode_plan` (id, `episode_number`), `bible_section` (id, `section_path`), `seam` (id), `tier` (id, `character_key`, `current_tier`, `requested_tier_values`) |
| `bible` | `BibleView?` | the bible's identity triple and its `sections` (`section_path`, `body`) |
| `seam` | `SeamView?` | the seam's identity triple and its `threads` (`thread_id`, `description`, `open_payoff_debt_ids`, `constraints`, `reserves_growth`, `status` — the DERIVED status) |
| `episodes` | `EpisodeView[]` | per episode: `episode_number`, `pack` (the identity triple), `title_en`, `title_th`, `synopsis`, `cliffhanger`, `reveals[]`, the ordered `scenes[]` (`scene_id`, `story_day`, `local_time`, `location_key`, `light_state`, `cast[]` of `character_key` + `framing`), `scene_count`, `estimated_runtime_ms`, `version_status` |
| `critic` | `CriticView` | `season` (the current season report: identity triple + `findings[]`) and `episodes[]` (`episode_number`, `report`); a finding is `severity`, `rule_id`, `target` (`kind`, `ref`, `episode_number`), `evidence` |
| `invalid_dependents` | `int[]` | the episodes of "Revise these too" — the CRITICAL `continuity-dependent` findings |
| `impact_preview` | `int[]` | the episodes a stopped repair round did not re-plan |
| `demands` | `DemandCountsView?` | `by_kind`, `characters_by_tier`, `total` — or `null` before the first finalization |
| `tiers` | `TierView[]` | the effective tier table sorted by key: `character_key`, `tier`, `role_kind`, `source` |
| `approve_blockers` | `str[]` | the Approve blockers as they read now (a preview; the callback is the authority; the budget attach is never pre-checked) |
| `round` | `RoundView` | `state` (`idle` / `planning` / `repair` / `revise`), `origin`, `members[]` (`job_id`, `job_type`, `episode_number`, `status`), `blast_radius` (`replanning_now`, `deferred`) |
| `cost_forecast` | `NotAvailableView` | `{"status": "NOT_AVAILABLE"}` — C's |
| `image_volume_projection` | `NotAvailableView` | `{"status": "NOT_AVAILABLE"}` — C's |

How B6 assembles a command: copy the `decision` block, add `season_id`, the `action` (`APPROVE` / `REJECT` / `REVISE`), a
fresh `idempotency_key`, and the action's `notes` (a Revise) or `reason` (a Reject) — proved by
`test_v3_story_lock_view.py` :: `test_the_read_route_carries_the_open_gate_and_its_decision_fields` and
`test_invalid_dependents_name_the_episodes_of_revise_these_too`, and end to end by
`test_b5_end_to_end.py` :: `test_reject_reopen_revise_and_approve_run_through_the_staging_apps_routes`. "Revise these too" is
a Revise with one note per `invalid_dependents` episode, each targeting that episode's `episode_plan` unit.
**B6 builds no backend transaction and no migration** (the 25 Nov 17:10Z ruling): its one open row in A5's code is
`_TAB_STAGE_JOBS` (finding 7).

**For B6 — the work ids and job types of the planning units** (`S/contracts/v3_story.py:1210`
`story_v3_logical_work_id`): `propose:<scope>` (`story_v3.propose`), `bible:<scope>` (`story_v3.bible`),
`plan:<scope>:<n>` (`story_v3.plan_episode`), `season-critic:<scope>` (`story_v3.season_critic`),
`profile:<scope>:<character_key>` (`story_v3.promote_profile`). Rounds never enter the work id; a failed unit projects
`BLOCKED (failed)` by it through `planning_waits`.

**For C — the seam B5 names and nothing more.**
- **The CD7 call site** — `S/story_v3/story_lock.py:578` `StoryLockHandler._enqueue_casting`, called last in `_approve`
  (`:404`); the type `CD7_JOB_TYPE = "cast_v3.enter_casting"` (`:96`); the fault point `"cd7"` (`APPROVE_FAULTS :92`).
  **Status: OR-1 is RULED A and BUILT (P9).** The job is enqueued when — and only when —
  `JOB_SPECS_BY_TYPE["cast_v3.enter_casting"]` exists. C's contract: the registered spec's `input_model` must validate
  `{season_id, track: "planning", expected_content_revision}` (the scoped V3 base `V3ScopedStepInput` satisfies it); the
  job's queue is the spec's; it arrives fenced at the POST-Approve `content_revision` (current at C's first claim, provided C
  declares the type in the runtime's `v3_job_types`); `logical_work_id = enter-casting:<scope>`; `causation_id` = the STORY
  LOCK approval event; one job per Approve per scope revision. Without C nothing is enqueued and C's own route is the trigger.
- **The approved-binding resolver** — `S/story_v3/finalization.py:642` `resolve_approved_story_lock(tx, store, *, scope,
  approval_event_id)`: the answer C's `CastBinding` builds on; its address is the approved document's own triple, never the
  scope's current fence.
- **`CAST_LOCK`** stays handlerless: it answers `NOT_AVAILABLE` and no CAST activation is ever opened
  (`test_cast_lock_answers_not_available_and_no_cast_activation_opens`).
- **The cost forecast and the image-volume projection** read `NOT_AVAILABLE` on the read model until C ships.
- The handler's `register_story_lock_handler` (`S/story_v3/story_lock.py:746`) is called at each of the three
  `build_b2_gate_registry` sites; B7's extension branch is refused by name in `binding()` until it ships (OB-12).

## LOCK-ORDER proposals

**One, as the brief expected — a guard-row extension, no rank row.** LOCK-ORDER v1.4.1's §3, the (v1.4, B) guard row, should
name `v3_lock_approval_provenance` beside B1's tables. As built: the table is written by exactly one path — the STORY LOCK
Approve callback's INSERT, an own-row write under the `#2a` row the decision already holds (LO-6) — and read by the
approved-binding resolver's plain SELECT. The tracer ranks explicit `FOR …` statements only and the table takes only those
two kinds of statement, so it emits no tracer event; `X/lock_tracer.py::L27_GUARDED_TABLES` is byte-identical to the base
(B5 did not add it on its own — fact 24).

No B5 transaction needed a rank v1.4.1 lacks, each cited in its package's lock audit: the season-critic completion = **#2a** →
the fence (SHARE, re-entrant) → **#4** `seasons` FOR UPDATE → **#5** its own job row via `finish_in` → the L27-guarded
documents → the join's plain reads → `advance_planning` / `open_gate` → the continuation `enqueue` → the L2 outbox leaf last;
the finalizing profile completion = the same chain with **#4 only when it may finalize**; the STORY LOCK Approve = **#1** →
**#2a** → **#4** → the episode rows and **#3** `episode_tracks` inserts (**W3**, own rows only) → **#7a** → **#7b** → the
binding INSERTs and the provenance INSERT → the planning state → **#5** the CD7 INSERT when registered; the Revise decisions
= **#1** → **#2a** → **#4** → **#5** the round's first-member enqueue; `reopen_v3_gate` = **#1** → the owner probe (a plain
read) → **#2a** → the admission checks → the activation INSERT. Every chain is under the enforce-mode tracer with no LO-1/LO-5
event (B-T6 m). `LOCK-ORDER.md` is not edited.

## Shared-registry edits — every file, every row

From `git diff --stat 73cd50e 644c96f` (the base to the head): 29 files under `microdrama/src` and `microdrama/migrations`,
+7,667 / −118 — the same at `c2e81e7`, `d3134df`'s production code. B5's OWN new modules are `prompts_b5.py`, `season_rules.py`, `demand_list.py`, `finalization.py`,
`season_critic.py`, `season_join.py`, `story_lock.py`, `revise_round.py`, `bible_revision.py`, `story_lock_view.py` and migration
`0084_v3_lock_approval_provenance.sql`. The files that existed at the base and that B5 edited:

| File | Packages | The rows (each strictly additive) |
|---|---|---|
| `S/core/v3_tracks.py` | P5 | **the one `S/core/` edit of the brief's list (OB-7)**: `AVAILABLE_PLANNING_EDGES` gains `"BIBLE": "PLANNED"`, with its comment |
| `S/core/jobs.py` | P9 | **OR-1 A's authorized seam edit**: `LockApproval`, `_prove_lock_approval`, the `lock_approval` keyword (default off) and its branch in `enqueue`. `S/workers/runtime.py` is NOT edited |
| `S/core/v3_gates.py` | P9 | **OR-1 A's authorized seam edit**: `GateBinding.lock_approval`; the hand-over at step 8. `S/core/v3_approvals.py` is NOT edited |
| `S/contracts/v3_story.py` | P2, P7, P10, P11 | **step inputs only, no record model**: `SeasonCriticStepInput.prompt_ref` (P2); the bible-provenance carrier pair `bible_version_written` / `bible_producing_round` on the plan and critic inputs (P7); `PlanEpisodeStepInput.revision_approval_event_id` and `BibleStepInput`'s `revision_prompt_ref` + carrier (P10, P11). `make contracts-check` stays 146 / 118 / 190; the generated `microdrama/contracts/` is byte-identical |
| `S/story_v3/episode_join.py` | P2, P7, P10 | the critic pin at the terminal continuation (P2); the automatic-repair stopping decision and B5's terminal continuation (P7); the bible member and the Revise carrier's set (P10) — B4's ONE join, extended additively |
| `S/story_v3/episode_critic.py` | P3 | the defaulted `effective_tiers` parameter on B4's `critique_episode` (the brief's listed row) |
| `S/story_v3/episode_assembly.py` | P10 | **beyond the brief's listed rows, with the reason recorded (P10's deviations)**: `seam_for_bible_version`'s tier-only fallback — the only alternative was a mixed embedded-tier Revise failing closed |
| `S/story_v3/plan_episode.py` | P7, P10 | the note carrier's read and its render (P10); the join's rows (P7) |
| `S/story_v3/promote_profile.py` | P7 | `complete_promoted_profile`: the `#4` predicate, the join, the finalization call, the fault hook below the join |
| `S/story_v3/bible.py` | P11 | `complete_bible`'s scoped branch (the join), the scoped round's generation pin in `resolve_bible_prompts` / `_pinned_text`, the handler's scoped branch. `prompts_b3.py` is byte-identical |
| `S/story_v3/tiers.py` | P10 | `apply_tier_update` and its refusals beside B3's promotion functions; nothing of B3's changed |
| `S/story_v3/commands.py` | P8, P12 | `_reopen_action`'s guards (a), (d), (e), the registry's handler in the effect, the probe order (P8); `story_lock_view` (P12) |
| `S/story_v3/lock_gate.py` | — | **unedited**: B4's duplicate-note-key subclass in it serves B2's LOCK handler; B5's `parse_revise` carries the same rule for STORY LOCK's own notes (`S/story_v3/story_lock.py:334` — "each note key once", refused before A1's recorder inserts), so L25's conditional widening did not fire (`test_duplicate_note_keys_are_refused_before_anything_commits`) |
| `S/pipeline/handlers.py` | P6 | the lane registration of `story_v3.season_critic` over the composed `story_step` (`admission=story_admission`) |
| `S/pipeline/mocks.py` | P2 | `mock_season_critic_output`, `mock_bible_revision_output`, their two `_DISPATCH` entries |
| `S/pipeline/world.py` | P2, P6, P8 | `register_b5_prompts(db)`, the critic's replacement binding, `story_v3.season_critic` in `v3_job_types`, the `StoryLockHandler` at the gate registry |
| `S/api/compose.py` | P2, P6, P8 | the same four rows at `build_services` |
| `S/pipeline/production.py` | P2, P8 | `register_b5_prompts(db)`; the `StoryLockHandler` in production's gate registry |
| `S/review/v3_api.py` | P12 | the one read route and one docstring line |
| `S/api/serve.py` | — | **unedited**, as the brief expected (the read route rides `story_v3`, threaded at `:83`) |

**Expected untouched — and untouched** (byte-identical to `73cd50e` at the head `644c96f`): `S/workers/runtime.py`, `S/llm/step.py`,
`S/core/v3_approvals.py`, `S/story/`, `S/story_v3/prompts_b2.py`, `prompts_b3.py`, `prompts_b4.py`, `bible_critic.py`,
`demands.py`, `store.py`, `S/review/v3_ui.py`, `S/review/v3_progress.py`, `X/lock_tracer.py`, the generated
`microdrama/contracts/`, and every applied migration byte (`0080`–`0083`).

The eight TEST files the six commits after P12 touch: `test_b5_end_to_end.py`, `test_v3_revise_round.py`,
`test_lock_order.py` (P13); `test_b4_end_to_end.py`, `test_v3_episode_join.py` (`a7afe36`); `test_b_t5_planning_role.py`
(`757dbef`); `test_v3_tier_revalidation.py` (`430eb16`); `tests/contract/core/test_core_public_surface.py` (`644c96f`).

**Shared TEST files (the listed rows — additions beside existing cases, never a weakening):**
`X/integration/persistence/test_migrations.py` (P1: `EXPECTED_TABLES`, the eighteen applied-head sites, the two new cases),
`test_season_owner_migration.py` and `test_t045_finality_migration.py` (P1's three sites); `X/unit/pipeline/test_pipeline_world.py`
(P6: the T029 subtraction empty, `story_v3.season_critic` in the positive set); `X/unit/api/test_serve_entries.py` (P12: 54
routes, 23 V3); `X/integration/v3/test_handler_availability.py`, `test_commands.py`, `test_v3_reopen_gate.py` (P5/P8: the
flipped pins, each narrower); `test_lock_order.py` (P7, P8, P13: B5's chains appended; B3's `:3312` case green unedited);
B4's — `test_v3_episode_join.py` (the absence pin flipped, P2), `test_story_v3_plan_episode.py` (the claimability pin flipped,
P6), `test_b4_end_to_end.py` and `b4_support.composed_plan` (the critic composed out where the chain is B4's own, P6; the route
count, P12); B3's — `test_story_v3_promote_profile.py` (one whole-result pin gains `"round_join": "no_b5_round"`, P7); **found by the sweep** —
B4's `test_b_t5_planning_role.py` (its source-scan guard names the one importer of the compatibility reader, B5's Approve — `757dbef`,
above); and the two B4 files whose WORDS B5's flips had left stale (`test_v3_episode_join.py`, `test_b4_end_to_end.py` — `a7afe36`,
comments and one docstring, no assertion); A3's — `tests/contract/core/test_core_public_surface.py` (`test_job_service_surface` names
`enqueue`'s `lock_approval` keyword, keyword-only and off by default — `644c96f`, the row P9's re-run list omitted); and B5's own
`test_v3_tier_revalidation.py` (its writing case owns its scope — `430eb16`).

## The end-of-build sweep

Run once, at the end — 28 Nov 2026 20:47Z to 29 Nov 00:24Z — on the committed tree of `feat/b5-lock`. **The production code is
that of `d3134df` (P12) throughout: every commit after it is test-only.** Three batches went red on the way; each red was a
test file another package's pin (or B5's own fixture) needed, each was fixed in its own test-only commit and its file re-run
green — none was a production defect.

**How it was cut and run.** `sweep_plan.py` planned the batches from per-test junit costs (this build's runs first, then B4's
sweep of the same base tree, `/tmp/claude-0/b4fix1/`), in each suite's own order, with a coverage check before the start (every
one of the 391 test modules of the five suites listed exactly once; no duplicates). Each batch is one bounded unit under
`systemd-run --scope -p CPUQuota=45%` (`run.sh sw-<name>`, `timeout -s INT -k 60 560`), with its log `sw-<name>.log` and its
junit `xml/sw-<name>.xml`; every batch ran the cases it was asked for. No batch overran its limit — the slowest was
`sw-unit1-7` at 395 s. One chain per background command, started only after the previous one's unit was gone. The order is the
brief's; the last row is insurance beyond the brief's list (the chain's verify runs those directories too). Not run, per the
brief: `make check`, V1 `make pilot`, `make v3-pilot`.

| Suite | Batches | Tests (unique, each at its LAST run) | Red on the way | Slowest batch |
|---|---|---|---|---|
| `tests/unit` | 13 | **3,484 passed** | none | 395 s |
| `tests/integration/pipeline` | 3 | **53 passed** | none | 320 s |
| `tests/integration/v3` | 24 (+ 3 re-runs) | **1,485 passed** | 2 | 336 s |
| `tests/integration/persistence` | 1 | **169 passed** | none | 171 s |
| `tests/contract` | 1 (+ 1 re-run) | **506 passed** | 1 | 306 s |
| the four other `tests/integration` directories — `llm_gateway`, `validation`, `scaffold`, `script_maker` (insurance) | 5 | **169 passed** | none | 337 s |
| **Everything** | 47 (+ 4 re-runs) | **5,866 passed, 0 failed, 0 skipped** | 3, all fixed | — |

*(B4's sweep of the same base tree: 5,627. B5 adds 237 cases in `integration/v3` and 2 in `persistence` — 5,866. The counts are
each test's at its last run: `sweep_unique.py` over the 51 junit files; the raw batch sums double-count the re-run files.)*

**Gates on the final tree `644c96f`** — `make lint`: "All checks passed!" / "807 files already formatted"; `make contracts-check`:
"contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK" (`final-lint.log`, `final-contracts.log`).

**The three reds, and what each one was.**

| Batch | The red | What it was | The fix (test-only) and its proof |
|---|---|---|---|
| `sw-v31-2` — 1 failed, 28 passed | `test_b_t5_planning_role.py::test_no_planning_module_names_a_forbidden_table_in_sql` — `assert ['story_lock.py'] == []` | B4's B-T5 source-scan guard pinned that NO module under `S/` imports the compatibility reader; phase-B §5.4 PB-10 / B-T9 g make B5's STORY LOCK Approve read every new episode back through it (`story_lock.py:74`). The brief did not list the flip | `757dbef` — the pin names that ONE importer and the one name it takes (`read_episode_story`, never the whole module); the scan's first assertion (the planning writer names none of the seven tables) is unchanged. Re-run: `sw-v31-2b`, the whole role file — 15 passed |
| `sw-v34-23` — 1 failed, 11 passed | `test_v3_tier_revalidation.py::test_an_unpromoted_extras_role_is_refused` — `Failed: DID NOT RAISE SchemaInvalid` | B5's OWN file (P10): a READ case and a WRITING case shared one module-scoped scope, and the sweep's planner listed a too-big file's node ids alphabetically, so the writing case ran first and consumed the role the refusal reads. In file order both pass — an order-dependent pair, not a product fault | `430eb16` — the writing case builds its own scope. Re-run: the very order that failed — `sw-v34-23b`, 2 passed; the whole file — `sw-v34-23c`, 13 passed. The planner now orders node-level items in file order |
| `sw-contract1-1` — 1 failed, 505 passed | `tests/contract/core/test_core_public_surface.py::test_job_service_surface` — `Left contains one more item: 'lock_approval'` | A3 pins `JobService.enqueue`'s exact parameters; P9's authorized `lock_approval` keyword (OR-1 A) was not in the pin, and `tests/contract` was not in P9's re-run list | `644c96f` — the pin names the parameter and asserts it is keyword-only and OFF by default, as the ruling requires. Re-run: `sw-contract1-1b` — 11 passed |

**Two more test-only commits the sweep's preparation made.** `262f854` — the reconciler twins assert that a B5 call the
scheduler recovers carries the gateway's provenance (B3's `CHECK.md`, item 1, on B5's own calls; its mutation red). `a7afe36` —
the words B5's flips had left stale in two B4 test files ("carries no pin"; "B5's handler does not exist"), no assertion changed.

**Every test file a later commit changed ran after the change:** the end-to-end file (in `sw-v31-2`, with `262f854`'s assertion),
`test_b4_end_to_end.py` (`sw-v31-1`) and `test_v3_episode_join.py` (`sw-v32-11`) after `a7afe36`, the role file, the tier file
and the contract pin after their fixes.

<!-- APPEND-CROSS-SECTIONS-HERE -->

## Fix round (29 Nov 2026) — the review's eight BLOCKING findings

One round on the review's head `92f6b9e` (`chains/b5/REVIEW.md`). **Seven findings are closed — one commit each (findings 2 and 3
share `1afbfe3`: both sit in `finalization.py` and their tests share a file). Finding 5 is OPEN — NEEDS RULING (below).** HEAD
`4650248`, branch `feat/b5-lock`, the worktree clean. No push, no merge, no migration, no contract moved (`make contracts-check`
reads 146 / 118 / 190).

| # | Finding (`REVIEW.md`) | Commit | What changed |
|---|---|---|---|
| 1 | `season_critic.py:534` closure revalidation skipped tier/bible/seam rounds and every pack before the earliest target | `be05434` | `rules.revalidate_stored` runs at every critic completion that carries a `repair_origin`: every stored pack is judged against the chain the CURRENT packs fold to, except the round's earliest regenerated episode; a round that regenerated no episode judges the whole season. `revalidate_forward` (the ONE join's stopping decision) is unchanged |
| 2 | `finalization.py:391` the key index read the first stored bible output | `1afbfe3` | `key_index_from_wires` gains `bible_wires`; `load_finalization_inputs` hands it every stored bible generation output |
| 3 | `finalization.py:553` the binding named pre-Revise continuity for surviving packs | `1afbfe3` | `finalization._standing_continuity` folds the chain from the bible's seed over the current packs; a stored record that differs is re-sealed as its next version (PB-9's pins to the same pack) before the binding names it, so a later Revise's planning reads the new chain |
| 4 | `season_rules.py:363` a `WARDROBE_CHANGE` authorization was never spent | `8c9fd4d` | one effect authorizes ONE change — the next one of that character into the outfit it names, effects read in story order — and is spent by it |
| 5 | `demand_list.py:278` prop + state has no exact scene usage | — | **NEEDS RULING**, below |
| 6 | `bible_revision.py:248` an untargeted seam's changes were dropped in silence | `81c340e` | when no note targets the seam, an output that returns it changed (or malformed) is one named invalid content attempt; returned unchanged, as the prompt asks, it stands |
| 7 | `core/jobs.py:435` a committed lock APPROVE passed the proof | `d11a959` (+ `8783393`, formatting only) | `_prove_lock_approval` also requires the approval row to be this transaction's own write: `a.xmin = pg_current_xact_id()::xid` |
| 8 | `story_lock_view.py:738` Tab 3 used a recomputed binding | `4650248` | the view reads the PERSISTED binding document at the scope's current fence for the episodes' version status and the blockers; the blockers now carry the callback's missing-document line; only the recomputed binding's hash is used |

**Red lines** — each test was run first on the unfixed tree; every red is a failing assertion or a wrong outcome, none an import or an
attribute error:

| # | Node id | Red (on) |
|---|---|---|
| 1 | `tests/integration/v3/test_v3_revise_round.py::test_an_unresolved_invalid_dependent_stays_reported_through_an_unrelated_revise` | `assert ('continuity-dependent', 2) in []` — after a tier-only Revise the report kept only the re-check's MAJOR (`92f6b9e`) |
| 2 | `tests/integration/v3/test_v3_story_lock_binding.py::test_a_seed_prop_the_accepted_bible_attempt_added_is_keyed_and_the_gate_opens` | `assert None == ItemKey(kind='PROP', logical_key='stall-ledger')` (`92f6b9e`) |
| 3 | `tests/integration/v3/test_v3_story_lock_binding.py::test_a_surviving_packs_continuity_is_the_new_chains_in_the_store_and_in_the_binding` | `holder(2) == ally` — episode 2's stored continuity still named the lead (`92f6b9e`) |
| 4 | `tests/integration/v3/test_v3_season_rules.py::test_each_wardrobe_change_effect_authorizes_one_change_never_a_later_one[no-third-effect]` | `assert [] == [('season_wardrobe_day_contradiction', 'CRITICAL', 3, 'scene-3')]` (`92f6b9e`); the `[with-a-third-effect]` control passed there too |
| 5 | `tests/integration/v3/test_v3_demand_list.py::test_a_prop_used_in_two_states_lists_each_states_exact_scenes` | `assert [] == ['closed', 'open']` (`4650248`) — on scratch branch `wip/b5-fix1-red` (`975cc8d`), NOT on the build branch |
| 6 | `tests/integration/v3/test_v3_revise_round.py::test_a_section_only_revise_refuses_a_seam_the_output_returns_changed` | `assert 1 == 2` — the changed seam was accepted and dropped (`92f6b9e`) |
| 7 | `tests/integration/v3/test_v3_story_lock_decisions.py::test_a_committed_lock_approvals_ids_pair_with_no_fence_one_ahead` | `DID NOT RAISE Conflict` — the job was enqueued (`8c9fd4d`) |
| 8 | `tests/integration/v3/test_v3_story_lock_view.py::test_the_view_reads_the_persisted_binding_and_names_a_missing_document` | `at index 4: 'current' != 'superseded'` (`92f6b9e`) |

**Green** — the seven fixed findings' nodes on the final tree (finding 5's node stays red by design, on its scratch branch). The
test files of every source the round changed ran before the rest of the suite: 372 passed (the twelve v3 files the changes touch,
plus `tests/unit/core/test_core_jobs.py` and the A3 surface pin).

**Test support added** (`b5_support.py`): `seeded_scope` — a lockable 24-episode scope whose bible seeds ONE prop over a private
scripted gateway (the lane's own mock seeds none and plans no scene prop), with `refused_first` (two stored bible outputs, the
accepted one second) and `script` (per-episode architect scripts); `cite_the_seed_prop`, `hand_the_seed_prop_to_the_ally`.

### Finding 5 — NEEDS RULING (not fixed in the round)

`demand_list.py:278`: B-T8 a lists "every … prop + state … used by any scene … with exactly its episodes and scenes", and phase-B §4.3's
PROP row carries "holders by scene". The derivation drops `state_key` and the prop-to-holder association, so a closed and an open
ledger are one demand naming both scenes — exactly what `test_the_proof_prop_flag_is_fail_safe_until_a_typed_link_exists` PINS
today ("the same prop in its other state is the SAME demand (the state is a field)" — a field the record does not have).

It cannot be closed inside the brief's rules: `LogicalDemandV3` (B1's record, a generated schema —
`contracts/schemas/v3_story/SeasonDemandListV3.schema.json`) has no field for a prop's states or its holders, and the brief's rule (c)
says "B5 adds **no** field to any record; the only contract edits are additive optional fields on **step inputs**", and "a generated
contract changes … stop with NEEDS RULING". The two readings the spec leaves open:

- **(A), proposed** — an additive optional field on the PROP demand, by analogy with `light_states` on the LOCATION demand (OB-4):
  `prop_states: [{state_key, usage: [DemandUsageV3]}]`, each state with exactly its episodes and scenes (holders per scene beside it,
  if the ruling wants "holders by scene" on the record too — phase C reads "holder/state per scene from the packs", so C does not
  need it). One prop stays one demand with the minter's id, which B4's assembly and C's `CastBinding` rely on. One B1 record changes;
  `SeasonDemandListV3`'s schema and examples regenerate; the pin above flips.
- **(B), rejected as a redesign** — one demand per `(prop_key, state_key)`: it contradicts `demands.prop_demand_key` ("its state is a
  field, not a demand"), changes every PROP demand id, and orphans the pack reference the two-way check resolves by id.

The red test on `wip/b5-fix1-red` reads (A)'s shape (`prop_states`); it goes on the build branch with the ruling's field names.

### The end-of-round sweep — every test file once on the final tree

5,874 passed, **0 failed, 0 skipped** — the builder's end-of-build 5,866 plus the round's 8 new test items. Counted from the junit
files by unique node: `tests/unit` 3,484 · `tests/contract` 506 · `tests/integration/v3` 1,493 · `llm_gateway` 88 · `persistence` 169 ·
`pipeline` 53 · `scaffold` 3 · `script_maker` 8 · `validation` 70. All 420 test files under `tests/` are covered, none left out
(checked against the directory listing). 56 batches, each under the 10-minute rule (five files over it ran as two chunks of node
ids in collection order), under `CPUQuota=45%` with the offline env.

- Stage 1, the changed sources' own test files, first: `s1-01`…`s1-09` — 285 passed in the twelve v3 files.
- The rest: `u-*` (21 unit directories and the root file in 28 batches), `int-*` (14), `contract-01` — 5,589 passed.
- **One false red, the runner's, not the tree's:** `u-testing_harness-01` — `test_harness_network_guard.py::test_unix_socket_is_allowed`
  failed with `OSError: AF_UNIX path too long` (1 failed, 142 passed). The test binds `tmp_path / "guard.sock"`, a Unix socket path is
  capped at 108 bytes, and this round's `--basetemp` sat under the long session-scratchpad path (pytest resolves a symlinked
  basetemp, so a short symlink failed the same way: `u-testing_harness-01b`). Re-run alone under the build brief's own short form,
  `--basetemp=/tmp/claude-0/b5f1-basetemp/<label>`: `u-testing_harness-01c` — **22 passed**. Every batch after it used that form.
  No product or test code changed for it.
- **Gates on the final tree** (`4650248`), from their own output lines: `make lint` — "All checks passed!" and "807 files already
  formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- Not run here, by the brief: `make check` as one command, `make v3-pilot`, V1 `make pilot` — the chain's verify runs them.

### Card candidates — NOT filed: `aivora-memory` `save_task` refused every try (`EMAXCONNSESSION`, max clients; four tries, the last after the sweep)

1. **Blocker, project `drama-box`** — finding 5, NEEDS RULING (the section above).
2. **Todo, project `drama-box`** — *a later member of the SAME Revise round can plan from a surviving episode's stale stored
   continuity.* `1afbfe3` re-seals a survivor's record at finalization, the round's END. Inside the round nothing does: with noted
   episodes 1 and 3, member 3 is enqueued at member 1's completion and its read phase (`episode_assembly`, the `continuity(n-1)`
   read) takes the state AS STORED — stale once episode 1's re-plan moved carried-forward state (a prop's holder, an outfit, a
   learned secret, the clock). The season rules then judge episode 3 against the folded chain, at B4's own severities. Fix site:
   re-fold the survivors at each member's completion (B4's `complete_episode` / the join), or read the folded chain in the plan's
   read phase. Outside the round's eight findings; not touched.
3. **Todo, project `drama-box`** — since `8c9fd4d` a `WARDROBE_CHANGE` effect is read in story order (a scene's beats before its
   wardrobe), as the rule's own words say ("at or before the scene"); before it, an effect anywhere in the episode authorized a
   change anywhere earlier in it. B4's architect prompt does not say where the effect's beat must sit relative to the scene that
   shows the outfit; a ruling should pin it in B4's rule text (one sentence).

### Deviations

- `d11a959` was committed with one line over the formatter's layout: the command chained `make lint` with `;`, so the failing lint did
  not stop it. The branch is never amended — `8783393` is the formatting follow-up (no assertion moves). Every later commit was gated
  with `&&`.
- Findings 2 and 3 share a commit (one source file, one test file); each has its own test and its own red line.
- The probe of PostgreSQL's transaction-id expressions (for finding 7) ran on an ephemeral test server; its script and output are in
  the session scratchpad, not in the tree.

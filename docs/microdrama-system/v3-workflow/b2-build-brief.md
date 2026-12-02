# B2 build (GLM): intake, `story_v3.propose`, the LOCK handler, and the D5 completion seam

Orchestrator: Opus, 23 Nov 2026.
- **Base:** the `feat/microdrama-m0-m4` head with B1 fast-forwarded in (code `5efe389`, docs
  `3a15518`), in a fresh worktree the launcher created for you. **HEAD is the head the launcher
  recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's first content
  line. (At brief time that head was `3a15518`; if your `git rev-parse HEAD` differs, the
  launcher's head wins — record it, do not "fix" it.) The migration tail there ends at B1's
  `0083_v3_episode_story_bindings.sql` — **B2 owns no migration** (below).
- **The design note does not exist yet; P0 writes it.** §11 gives B2 its note **"with the diff"**:
  package P0 writes `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B2-design-note.md`
  (main checkout, absolute path — like the report; **not committed**) **before any code**. It pins,
  at minimum: the D5 seam's shape as OB-1 pins it; the LOCK handler (Approve/Revise/Reject,
  blocker placement PB-11, registration); the intake / Mode A refusal (the one idempotency
  transaction, `create_v3_season_in` delegation, `MODE_UNAVAILABLE` before any write); the propose
  handler's validation order and repair-round ladder; the V3 screening projection's field mapping
  (PB-16); the proposal prompt text and its registration; the fault-injection mechanism for the
  commit-boundary crash case; every route/handler surface; every test home. **No separate critique
  step.** The note is the build's authority: keep it current as the build proceeds (update before
  every commit; the orchestrator commits it), and list **each such edit** in the report under
  "Design-note edits". If anything proves impossible against the code, stop at a red test and
  record a finding — never redesign phase B, never weaken an acceptance test, never reopen A1's,
  A2's or B1's notes or builds.
- **Risk:** B2 touches three shared surfaces that must not move for V1/A1/A2: (a) the runtime's
  finish path (D5) — a handler that does **not** return `CompletedInTransaction` must finish
  exactly as today, V1 byte-identical; (b) A2's `create_v3_season`, refactored onto the extracted
  `create_v3_season_in` with no behaviour change (A2's tests pass unedited); (c) A1's decision
  transaction — the LOCK handler rides it (`conditions(tx, binding)` common prerequisites only,
  PB-11) and A1's own gates must not move.
- **Scope: B2 only.** B3–B5 own the bible, episode planning, season critic and STORY LOCK
  packages; the extension flow, intake replacement and `edit_tier` are post-pilot B7. See
  "Not in B2".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Write the design note (P0)** — see above; no code before it exists.
3. **Re-verify the code anchors at YOUR base** (readiness (10), OB-9): B1 changed
   `S/contracts/v3.py`, `S/contracts/v3_story.py`, `S/story_v3/*`, `S/references/v2_planning.py`
   and (fix round) `S/story_v3/reader.py`, `S/pipeline/v3_pilot.py`, `S/review/v3_api.py`,
   `S/editing/variants_service.py`; its `claim` change moved the `S/core/jobs.py` finish family.
   Sweep the anchors below at your HEAD (grep the symbol, then Read the lines — never bulk-read),
   and record every drift line in the report's "Anchor drift" section. Known drift at `3a15518`
   (brief-time facts — re-verify, don't trust): `runtime.py:412` → handler call at **`:349`**,
   `self._finish(...)` at **`:418`**; `jobs.py` — `_lock :409` exact, `_holds_lease :1022` →
   **`:1043`**, `finish :1066` → **`:1087`**, `_apply_finish :1100` → **`:1121`**,
   `finish_with_operation :1133` → **`:1154`**, `enqueue :463`, the `claim` `handler_job_types`
   parameter at **`:841`** (filter at `:882/:888`); `v3_tracks.py` — `AVAILABLE_PLANNING_EDGES
   :84` exact (still `{}`), gate map `:87`, `open_gate :570`, `advance_planning :754`,
   `create_v3_season :1024` with the inner `action` now at **`:1047`** (spec says `:1046-1084`);
   `research/service.py:313` stale (`require_workflow` cites at `:370/:899`);
   `review/intake.py:676` stale (grep the V1 wizard route). B1's report "Anchor drift" section has
   the fuller table — read it.
4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E
   'migrations/[0-9]' | sort | tail -3` must end `0080..0083` (B1's). **B2 adds nothing there.**
5. Write `b2-build-REPORT.md` (see "Report") with a "Resume here" section before your first
   commit; update it before every commit.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B2 row** and its prerequisites; §2 (records —
   `ConceptIntakeV3`, `ProposalRoundV3`, `SeasonProposalV3`; identity; the generation-round
   identity PB-2); §2.2 (the limits B2 enforces at validation: `episode_count ==
   requested_episode_count` C-M15; briefs 3–6); §2.4 **D1–D5 as pinned** — D5's "Mechanism
   (pinned)" is **B2's to build** (OB-1); §3 in full (§3.1 intake + Mode A; §3.2 the proposal
   job; §3.3 LOCK decisions + PB-11 blocker placement); §7.1 (the continuation idiom — the seam's
   shipping schedule pins **B2: proposal completion plus LOCK opening, including the B2
   commit-boundary crash case**); §7.2 (the job table's `story_v3.propose` row); §7.3 (the
   proposal prompt is **B2's**; the registry acceptance OB-3); §7.4 (calls, fence, waits,
   offline); §9 (both command rows ship their effects in B2: `submit_v3_intake`,
   `reopen_v3_gate` at the LOCK gate); §12 **B-T3** (B2's only gate); §13 (O-B1..O-B6); §20
   (finding map + "Deferred after the pilot" — B7's list).
2. **`B1-design-note.md` v0.4** — what B2 builds on: §2.2 (the store discipline B2's writes
   ride), §2.5 (the prompt registry B2 registers into — `owner_package='B2'`), §5 (the D5
   register row; D6's enforced vocabularies a B2 identifier must be checked against), §6 (the
   `story_v3.propose` registration, its `ProposeStepInput` fields and round allocation; the
   B1-11 claim skip that ends when B2 installs the handler), §7 (both command rows' full A1 §6
   shapes — transaction, events, replay identity), §8 (rows 5–8: the intake, reopen and D5
   transaction audits), §9 (the B-T3 preparation row: generation-linkage recovery —
   changed-input collisions, terminal retry, retention of successful siblings).
3. **`b1-build-REPORT.md`** — what actually shipped: the package table, "Anchor drift",
   "Design-note edits" (B2 respects each as pinned), "Shared-registry edits", and the fix-round
   section (the six BLOCKING findings — especially #1: the LOCK Approve target validator at
   `S/contracts/v3.py::_decision_rules`).
4. **`phase-b-v07-REPORT.md` "Build readiness" (1)–(10)** — binding. Points **(1), (3), (4)'s
   B2 edge, (5)** are B2 steps (below); points (2), (6), (7), (8), (9) are NOT in B2 (below);
   (10) is every build's Step 0.
5. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-6, §2 ranks (#2a/2b, #4, #5; L2 leaf last), **§3's
   (v1.4, B) guard row** (`v3_story_documents`, `v3_episode_story_bindings`, the B-2
   generation-round rows — guarded by the owning season's L27), the OB-1/OB-2 change-log rows,
   §7 (the tracer). Cite ranks; never edit the file (below).
6. **`DECISIONS.md` §"Phase B: Opus review rulings (operator, 22 Nov)"** — OB-1 (the pinned D5
   mechanism: `CompletedInTransaction` + `JobService.finish_in`), OB-6 (`create_v3_season_in`
   extraction, no behaviour change), OB-7 (`IDEA → PROPOSED` in `AVAILABLE_PLANNING_EDGES`),
   OB-14 (fresh idea = new season; `reopen_v3_gate` stays), and the branch ruling Phase B builds
   from.
7. **The code surface at YOUR base** (anchors from the spec/note; re-verify per Step 0):
   `S/workers/runtime.py` (`WorkerRuntime._execute` — the handler-call/`_finish` pair D5 splits;
   `WorkerDeployment`/the handler-availability set B1 wired); `S/core/jobs.py` (`finish`,
   `_lock`, `_holds_lease`, `_apply_finish`, `finish_with_operation`, `enqueue`, `claim`);
   `S/core/v3_tracks.py` (`AVAILABLE_PLANNING_EDGES :84`, `advance_planning`, `open_gate`,
   `advance_planning_for_decision`, `create_v3_season` + its inner `action`); `S/core/v3_gates.py`
   (the decision machinery, the missing-V3-handler `NOT_AVAILABLE` branch ~`:383`);
   `S/core/workflow.py` (`require_workflow`); `S/contracts/v3.py` (`V3DecisionCommand`,
   `_decision_rules` — the LOCK-Approve target requirement; `V3ScopedStepInput`'s fence base);
   `S/contracts/v3_story.py` (`ProposeStepInput :997`, `STORY_V3_JOB_TYPES :1044`,
   `ConceptIntakeV3`/`ProposalRoundV3`/`SeasonProposalV3` models, `V3_LIMITS`);
   `S/contracts/jobs.py` (the five registrations); `S/story_v3/store.py` + `prompts.py`
   (`register_prompt :36`, `resolve_prompt :86`); `S/llm/step.py` (`LlmStep`, `FrozenLlmCall
   :118`, the provider-op settle `:830-880`); `S/research/originality.py` (`screen_concept :179`
   and the pure token-comparison helpers beneath it); `S/research/service.py` + `S/review/intake.py`
   (V1-only, behind the guards — untouched); `S/review/v3_api.py` (the route surface pattern,
   `decide_form`). Tests: `X/integration/v3/` (B1's homes — `test_lock_order.py`,
   `test_story_v3_claim_availability.py`, `test_story_v3_store.py`, `test_v3_llm_prompts.py`),
   A1's decision suites (`test_decision.py`, `test_commands.py`, `test_v3_gate_actions.py`,
   `test_handler_availability.py` — grep `V3DecisionCommand` and `create_v3_season` in `X/` for
   the exact homes), `tests/lock_tracer.py`, `X/conftest.py`.

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase B.

## What B2 is (and is not)

- **The D5 completion seam (OB-1, readiness (1))**: (a) the runtime outcome
  `CompletedInTransaction(job_id)` that `WorkerRuntime._execute` records in its `RunReport`
  **without** calling `_finish`; (b) `JobService.finish_in(tx, job_id, *, worker_id, outcome,
  now)` running the existing `_lock` (FOR UPDATE) → `_holds_lease` → `_apply_finish` sequence
  inside the caller's transaction, as `finish_with_operation` does. The completing handler's one
  transaction takes, in this order (v1.4 §2): **#2a** `season_tracks` FOR UPDATE → `fence` on the
  held rows (re-entrant) → **#4** `seasons` FOR UPDATE **only if** this completion may advance
  planning or open a gate → **#5** its own job row via `finish_in` (FOR UPDATE first — never
  `lease_guard` SHARE first, LO-5) → `v3_story_documents` writes (L27-guarded) → the join read
  over persisted members (plain reads) → `advance_planning` / `open_gate` (re-entrant; activation
  INSERT is LO-6) → continuation `enqueue` if any (INSERT) → the L2 outbox leaf last. A handler
  that cannot complete (stale, cancelled, lease lost) returns an ordinary outcome and the runtime
  finishes as today. The LlmStep has already settled its provider operation in its own
  transaction, so `_apply_finish` sees no in-flight operation.
- **`create_v3_season_in` (OB-6, readiness (5))**: extracted from `create_v3_season`'s inner
  `action`; `create_v3_season` calls it (its own `execute` opens the transaction and delegates —
  never a nested `execute`), with **no behaviour change** — A2's exact event set and replay
  semantics unchanged, its tests pass unedited.
- **`submit_v3_intake(mode, idea_line, hints, requested_count)`** per B1 §7 row 1: human session
  + CSRF + idempotency key; **one outer intake idempotency transaction** — idempotency row →
  `create_v3_season_in` (A2 §7's audited writes) → `ConceptIntakeV3` v1 → generation-round row →
  enqueue `story_v3.propose` round 1. **Mode A refusal:** only `mode = TITLE` is admitted;
  `TREND` is refused `MODE_UNAVAILABLE` **before any write** (C-N12); the form shows Trend
  research disabled with its reason. **A fresh idea after a Reject is a new `submit_v3_intake`
  — a new season, a new scope (OB-14).**
- **The `story_v3.propose` handler**: one `LlmStep` (role Opus, O-B4) producing 2–3 materially
  distinct `SeasonProposalV3`; round *k* > 1 carries the revision notes. Validation: schema →
  V3 limits (**`episode_count == requested_episode_count`**, else CRITICAL, C-M15) → originality
  and rights notes present → the name screen. **The V3 screening projection (PB-16)**: a V3
  sibling over the existing pure token-comparison helpers with an explicit proposal-field mapping
  and BLOCKED/FLAGGED/UNKNOWN behaviour — it **never manufactures a legacy `SeasonScope`**. Invalid
  output: a repair round with a new `logical_call_id` — 1 initial + 2 repair = 3 content attempts
  (C-N9), then the job fails → `BLOCKED (failed)`. **A failed round's retry is a replacement
  job** — fresh execution-attempt key (the semantic key incl. the generation-round identity),
  unchanged `logical_work_id` (PB-2); successful earlier rounds' `ProposalRoundV3` versions are
  retained. **The proposal prompt (§7.3)**: registered in B1's registry with
  `owner_package='B2'`; the persisted step input carries `prompt_ref = {prompt_id, version,
  text_sha256}` (OB-3, readiness (3)) — never inside the frozen call — and `prompt_text` is the
  deterministic render over untrusted-document inputs. The fence: the input's
  `expected_content_revision`; a stale result is quarantined, never written as current.
- **Proposal completion through the seam (§3.2)**: write the `ProposalRoundV3` version;
  `advance_planning(IDEA → PROPOSED)` runs **only on the scope's initial proposal completion**
  (PB5-3) — B2 adds the plain edge to `AVAILABLE_PLANNING_EDGES` (OB-7, readiness (4)); every
  Revise completion **retains `PROPOSED`**; then `open_gate(SEASON_CONCEPT, season, binding =
  canonical_hash({round record_id, version, content_sha256}))` **stamped with the final
  revisions**. **The B2 commit-boundary crash case (PB5-2)**: process death at the commit boundary
  leaves no half-finished join — recovery re-evaluates over persisted members; the job is
  finished exactly once; the runtime does not finish it again.
- **The LOCK handler (V3 `SEASON_CONCEPT`, §3.3)**, registered only in compositions where phase
  B has shipped (before that, V3 LOCK returns `NOT_AVAILABLE`). **Approve**
  (`target = {kind: PROPOSAL, id: proposal_id}`, validated against the bound round's slots):
  Approve-callback blockers checked **at the start of the callback, in the same rollback
  transaction** (PB-11) — the target is in the bound round; `episode_count` is 20–30 and equals
  the requested count; then record the approval, LOCK authority = the proposal's
  `content_sha256` + the event ID, `PROPOSED → LOCKED`, enqueue `story_v3.bible` (B3's handler —
  B1 registered it enqueue-allowed; the B1-11 claim skip keeps it queued until B3). **Revise**
  (+ notes, ≥1): the activation closes; enqueue `story_v3.propose` round *k*+1; the whole round
  regenerates with every note passed to the prompt (C-N3); planning stays `PROPOSED`; the job
  opens the next activation. **Reject**: no concept authority; planning stays `PROPOSED`; the
  season is never cancelled; re-entry is `reopen_v3_gate` or a fresh intake (OB-14).
- **`reopen_v3_gate(gate, scope)` at the LOCK gate** (B1 §7 row 2): owner scope enforced
  (PB5-1); prerequisites — the gate's scope was rejected with planning `PROPOSED` and its
  required work completed; **refused after Approve and during Revise regeneration**; expected
  revision matches; the gate's phase handler is registered; no activation already open for the
  (gate, scope). Effect: opens a fresh activation over the **recomputed current binding**,
  preserving every prior decision (PB-14). The STORY LOCK gate becomes decidable with B5's
  handler — B2 ships the LOCK gate only.
- B2 is **not**: anything in "Not in B2" below.

## Packages (commit each one; never amend)

B-T3's clauses map to packages as marked; the report carries the full clause → test mapping. Test
files are named here; any split or rename is a recorded deviation pinned in the note first.
**Targeted tests only while working; the full suites run ONCE, at the end** ("Test rules").

- **P0: the design note.** Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/
  B2-design-note.md` (main checkout; not committed) per the header bullet, before any code. Pin
  everything the build leaves open, cite `file:line` at your base, and record in it the anchors
  swept in Step 0. No commit; no critique step.
- **P1: `create_v3_season_in` extraction + `submit_v3_intake` + Mode A refusal.** The extraction
  (OB-6) with A2's suite green **unedited**; the intake command + route per B1 §7 row 1 (one
  outer idempotency transaction; exactly one `season.created` with payload
  `{season_id, workflow_version}`, first success only; a matching replay emits none); Mode A
  refused `MODE_UNAVAILABLE` before any write; `ConceptIntakeV3` + generation-round row + round-1
  enqueue; a fresh intake after a Reject makes a new season (OB-14). Tests: new
  `X/integration/v3/test_v3_intake.py` + A2's `create_v3_season` suite (grep its home) +
  `X/integration/v3/test_story_v3_store.py` (intake document round-trip). **B-T3 (Mode A
  clause; the OB-14 fresh-idea clause; the Mode B intake + round-1 enqueue clauses).**
- **P2: the D5 seam primitives.** `CompletedInTransaction(job_id)` + `JobService.finish_in`
  (OB-1) with the pinned v1.4 chain; the ordinary-outcome path untouched (a handler that does
  not complete finishes as today — V1 byte-identical; re-run the workers/runtime suites);
  `finish_in` refuses a stale/cancelled/lease-lost job exactly as `finish` does. Tests: new
  `X/integration/v3/test_completion_seam.py` (stub handlers: the outcome recorded without
  `_finish`; the job finished exactly once inside the caller's transaction; the crash-mechanics
  probe — the fault-injection hook the note pins, exercised here against the stub) +
  `X/integration/v3/test_lock_order.py` extended with the seam chain's conformance (no LO-1/LO-5
  event — prepares B-T6, **not gated here**) + `X/unit/workers/`. **B-T3 (the seam's
  finished-exactly-once mechanics; the crash case itself is gated at P3, on the real handler).**
- **P3: the proposal prompt + the `story_v3.propose` handler + the screening projection + edge
  activation + completion.** Everything in the fourth and fifth "is" bullets: prompt registration
  (`owner_package='B2'`) and the `prompt_ref` pin; the handler with its validation order,
  repair ladder (3 content attempts → `BLOCKED (failed)`) and replacement retry (PB-2,
  generation-linkage recovery — the changed-input `IdempotencyConflict` and the terminal retry
  clauses from B1 §9); the screening projection (PB-16) with its BLOCKED/FLAGGED/UNKNOWN cases;
  `IDEA → PROPOSED` activated in `AVAILABLE_PLANNING_EDGES` (OB-7 — the **only** edge B2
  touches); initial completion advances planning, Revise completion retains `PROPOSED` (PB5-3);
  `open_gate(SEASON_CONCEPT, …)` with the canonical-hash binding; **the B2 commit-boundary crash
  case as an explicit test (PB5-2)** — death at the commit boundary, then recovery re-evaluates
  over persisted members: exactly one completion, the job finished exactly once, the gate opened
  at most once; the claim-availability story flips (the handler installed → the job claims —
  re-run `X/integration/v3/test_story_v3_claim_availability.py`). Tests: new
  `X/integration/v3/test_story_v3_propose.py` + new `X/integration/v3/test_v3_name_screening.py`
  (+ the pure helpers' existing unit home — grep `screen_concept` in `X/`) + the claim-availability
  and prompt-registry suites. **B-T3 (Mode B → 2–3 proposals; the C-M15 count refusal; the PB-2
  replacement/retry clauses; the PB5-3 initial-vs-Revise clauses; the seam's one-atomic-completion
  and crash clauses).**
- **P4: the LOCK handler.** Approve/Revise/Reject per §3.3 through A1's decision transaction;
  the PB-11 blocker placement (common prerequisites in `conditions`; Approve-specific blockers at
  the callback start — an open CRITICAL or failing prerequisite disables Approve while Revise and
  Reject stay usable); the D2 target validated against the bound round's slots (`_decision_rules`
  already enforces the shape — the handler enforces membership); idempotent replay; a stale
  binding refused; Revise regenerates the whole round with the notes carried (C-N3); Reject
  leaves `PROPOSED`, cancels nothing; the `story_v3.bible` enqueue on Approve (queued, handlerless
  until B3 — assert it exists and stays queued); registration (V3 LOCK `NOT_AVAILABLE` where B2
  has not shipped). Tests: new `X/integration/v3/test_v3_lock_decisions.py` + A1's decision
  suites (`test_decision.py`, `test_v3_gate_actions.py`, `test_handler_availability.py`,
  `test_commands.py` — grep the homes) re-green unedited. **B-T3 (the LOCK decision clauses:
  stale binding, idempotent replay, Revise regeneration, Reject semantics).**
- **P5: `reopen_v3_gate` at the LOCK gate.** The command + route per B1 §7 row 2 with the PB5-1
  lifecycle guards (refused on an approved scope; refused during Revise regeneration; expected
  revision mismatch refused; handler-registered prerequisite; no double activation) and the
  PB-14 re-entry (fresh activation over the recomputed current binding, prior decisions
  preserved). Tests: new `X/integration/v3/test_v3_reopen_gate.py`. **B-T3 (the re-entry-guard
  clauses).**
- **P6: B-T3 end to end + V1-unchanged sweep.** The Reject → `reopen_v3_gate` → Revise path as
  one named end-to-end test deciding on a fresh activation with prior decisions preserved; one
  named test per B-T3 clause not already covered; the V1-unchanged sweep (A1/A2/A3 suites
  re-green; `make lint` + `make contracts-check`); the report's clause → test mapping complete.
  **B-T3, every clause named.**

## B-T3 clause → package map (the report restates this with file :: case)

| B-T3 clause | Package |
|-------------|---------|
| Mode A refused before any write | P1 |
| Mode B → 2–3 proposals | P3 |
| `episode_count` ≠ `requested_episode_count` refused CRITICAL (C-M15) | P3 |
| stale binding refused; idempotent replay (LOCK decisions) | P4 |
| Revise regenerates the whole round, notes carried (C-N3) | P4 (decision) + P3 (round *k*+1 job) |
| Reject leaves `PROPOSED`, doesn't cancel | P4 |
| completion + LOCK opening through the D5 seam — one atomic completion, finished exactly once, runtime does not finish again — **including the commit-boundary crash case (PB5-2)** | P2 (mechanics) + P3 (the real-handler gate, crash case explicit) |
| failed round's retry = replacement job, fresh execution-attempt key, unchanged `logical_work_id` (PB-2) | P3 |
| re-entry guards: `reopen_v3_gate` refused on an approved scope (PB5-1) | P5 |
| Reject → `reopen_v3_gate` → Revise on a fresh activation, prior decisions preserved (PB-14) | P5 + P6 (end-to-end) |
| fresh idea after Reject = new `submit_v3_intake`, new season, new scope (OB-14) | P1 |

## Not in B2 (do not start these)

Build-readiness points owned by B3–B5 or already shipped, and the spec's cuts:

- **(2) `StoryV3Store`'s no-lock L27 discipline** — B1 shipped it; B2 only writes through it.
- **(4)'s other edges**: `LOCKED → BIBLE` is **B3's**; `BIBLE → PLANNED` is **B5's**. B2 activates
  `IDEA → PROPOSED` only.
- **(6) The CD7 `cast_v3.enter_casting` enqueue** at STORY LOCK Approve — **B5** (C registers
  the type).
- **(7) The `episode_number ≥ 9000` refusal** — B1 shipped it in `V3ProductionLimits`; B2
  enforces it where its own records carry numbers (none do).
- **(8) The B-T1/B-T2 no-drift oracle** — B1's gate; B2 must simply not regress it (the chain's
  verify runs `make contracts-check`; do not touch the V1/V2 contract modules or any applied
  migration byte).
- **(9) B-T5's restricted-role mechanism** (OB-16(a)) — **B4**.
- **B3's packages**: `story_v3.bible` + the bible critic; tiers + promotion; bible completion
  plus continuation through the seam; the `LOCKED → BIBLE` edge; the bible, promoted-profile and
  bible-critic prompts. Gate B-T4.
- **B4's packages**: `plan_episode` + continuity state + the episode critic + translation; the
  architect/translation/episode-critic prompts; the seam's episode-continuation joins; the B-T5
  DB-role mechanism. Gates B-T5, B-T6.
- **B5's packages**: the season critic + repair + closure revalidation; the demand list;
  `StoryLockBindingV3`; the STORY LOCK handler + episode rows + bindings (season branch only);
  the `TIER`-targeted Revise; the `BIBLE → PLANNED` edge; the season-critic prompt;
  `reopen_v3_gate` at the STORY LOCK gate; migration B-6 (**0084** — B5's). Gates B-T7..B-T10.
- **B6**: tabs 1–3 (B-T12).
- **Post-pilot B7** (§20 "Deferred after the pilot"): the extension flow (`create_extension`,
  PB-8/PB5-4/PB-9/PB-7, migration B-5, B-T11), `replace_v3_intake`, the standalone `edit_tier`,
  `reopen_v3_gate`'s extension scope.
- Also not B2's: any consumer migration (D/E/F own their moves to the V3 reader); any edit to
  `LOCK-ORDER.md`, `v2_contract_documents`, the V1/V2 contract modules, A1/A2/A3 behaviour, or
  any applied migration byte; the UI (B6 — B2's routes are API/command surface only, no tabs).

## Migrations

**B2 owns none.** §2.4 allocates 0080–0083 to B1 (shipped) and 0084 to B5 (B-6); B-5 is cut with
the extension branch (B7's). Everything B2 persists into already exists (B1's four tables + A's).
Re-audit the tail at your base and record it in the report. **If B2 seems to need a migration,
stop with NEEDS RULING** — report it, say it in the final message, build nothing. Do not
renumber, do not allocate, do not edit any applied migration byte.

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 already carries the (v1.4, B) guard row for B2's document
  writes, and OB-1's completion chain uses existing §2 ranks only (#2a/→#2b → fence → #4 → #5,
  L2 leaf last) — recorded in its 1.4.1 change-log row. If any B2 transaction cannot be expressed
  in v1.4.1's ranks/guards, that is a red test + finding; **propose the row in the report** under
  "LOCK-ORDER proposals" (expected: none — say so explicitly).
- **Shared test files** (every edit listed in the report under "Shared-registry edits"):
  `X/integration/v3/test_lock_order.py` (the seam-chain conformance cases),
  `tests/lock_tracer.py` (only if the note pins a registration change — expected none),
  `X/unit/pipeline/test_pipeline_world.py` (the T029 handler invariant — B2 installs the first
  `story_v3.*` handler; if the invariant's `STORY_V3_JOB_TYPES` subtraction must narrow to the
  still-handlerless four, that is a listed row, not a silent edit), A1's decision suites (only
  additions beside existing cases — never a weakening), `S/core/jobs.py` + `S/workers/runtime.py`
  (shared A1/A3 surfaces — the D5 additions must be strictly additive; the ordinary finish path
  byte-identical). `X/integration/v3/test_discriminator.py` stays unedited.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b2-intake`, branch `feat/b2-intake`, created by the
launcher from the `feat/microdrama-m0-m4` head. HEAD is that head; do not rebase, merge or move
the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits
  (`wip/b2-p<N>-red`), restored onto the build branch.
- **Resume:** write `b2-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/`
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-build-REPORT.md`); you do not
  commit it, and you do not commit `B2-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit
  on a scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests — the new tests named above plus the test files of
  the code you touched (the seam package includes `X/unit/workers/` and
  `X/integration/v3/test_lock_order.py`; the decision package includes A1's decision suites; the
  intake package includes A2's `create_v3_season` suite; the propose package includes
  `X/integration/v3/test_story_v3_claim_availability.py` and `test_v3_llm_prompts.py`). After a
  fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can
  run ~an hour; keep each command under 10 minutes; split by file if one directory still
  exceeds it), then `tests/integration/pipeline`, then `tests/integration/v3`, then
  `tests/contract`, then `make lint` + `make contracts-check`. Each command under 10 minutes
  (split further if needed). Do not run the full `make check` or V1 `make pilot` — the chain's
  verify runs them (the spec's "V1 pilot green at every B gate" is the orchestrator's gate); you
  prove the suites.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under
  the network guard). The offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK
  MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
  MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/b2-basetemp` (an absolute path). No interactive pytest flags.
  `make lint` before every commit (unmasked — never `make lint | tail`). `make contracts-check`
  after every contract-touching commit.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests
  alike.** Every B2 test uses A0's fake gateway / fake `LlmStep` adapter with scenario scripts
  (valid, invalid, refused, deferred, crash mid-call). No B2 test calls `claude`, ai-route or the
  network. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's
  safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- **the B-T3 clause → test mapping** — every clause, each naming its file and cases;
- **the migration tail re-audit** (expected: unchanged, 0080–0083, none added);
- **Design-note edits** — every place the build pinned something `B2-design-note.md` left open;
- **LOCK-ORDER proposals** (expected "none" — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's line refs (Step 0);
- deviations; findings (anything B2 needs from the spec, the note or B1's build that they lack);
  pending-ruling items; "Resume here".

Top marker when done (its own line within the report's first 12): `B2: ALL PACKAGES DONE`.
Final message: one line per package (commit and what it proved), then the final test counts.

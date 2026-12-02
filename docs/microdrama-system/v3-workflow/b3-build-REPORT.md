# B3 build report — the bible (`story_v3.bible`), the bible critic, tiers + promotion, and `story_v3.promote_profile`

B3: ALL PACKAGES DONE

**Base SHA (Step 0, `git rev-parse HEAD` at start): `b5f15a43a1595c91bb238cab2107300811706dc6`** — the
launcher's head (B2's fix2 commit, "b2 fix2 - the check's six BLOCKING findings"), one commit past the
brief-time `c93e464`. The launcher's head wins: recorded, not "fixed". Worktree
`/root/AIVORA/drama-box/.scratch/b3-bible`, branch `feat/b3-bible`; never rebased, merged or moved.

Builder: GLM (this file is the resume point; updated before every commit).

## Resume here

**FIX ROUND (25 Nov 2026, 17:50 UTC): DONE — the Codex review's four BLOCKING findings at `888e25c`, one
test per finding (finding 3 has two layers, one test each), tests and fixes in one commit, `46637e0`, on
`feat/b3-bible` (the "Fix round" section at the end of this file has the detail). The sweep is green on the
fix-round tree — 5,240 passed, 0 failed (unit 3,460; integration/pipeline 53; integration/v3 885; contract
506; the other integration directories 336); `make lint` and `make contracts-check` are green (146 / 118 /
190). The tree is clean; nothing was pushed, merged, rebased or stashed. Nothing is pending from the
builder. Design note: v0.7 (§18 item 22).**

**State before the fix round (25 Nov 2026, 07:05 UTC): B3 — ALL PACKAGES DONE (P0–P6). Everything is committed on `feat/b3-bible`; the tree is clean; the end-of-build sweep is green (4,898 passed, plus 336 in the integration directories
  the brief's list does not name — 5,234 in all); nothing was pushed, merged, rebased or stashed. Nothing is pending from the builder.**

- **Commits on `feat/b3-bible`** (base `b5f15a4`, never rebased or moved): P1 `6c2007c`, P2 `aee0779`, P3
  `0d93fb8`, P4 `4c2ad00`, P5 `1b1ba86`, P6 `888e25c` (HEAD). P0 is the design note (v0.6, main checkout, not
  committed).
- **P6 proved:** B-T4 end to end through the REAL surfaces with no scripting — the staging worker's own two
  calls (`build_handlers(world)`, `world.runtime(handlers)`): intake → propose → LOCK Approve → the bible job
  claimed and completed → planning `BIBLE` → `story_v3.plan_episode(1)` QUEUED and still QUEUED; the staging
  APP's own routes (`serve._build_app(world)`: `POST /v3/intake`, the decision route) carry the same path; a
  bible job that blocked is completed by the operator's `retry_failed`; one end-to-end case per B-T4 clause
  and a pinned clause → test mapping; the staging app's route set is exactly the B2 head's (53 routes, 22 V3);
  `BLOCKED (failed)` is A1's derived `track_waits` row, now asserted where a test claims it.
- **P1–P5 proved:** P1 — the three optional step-input pins; `prompts_b3.py` (three versioned prompts,
  `owner_package='B3'`, the Joey digest byte-identical, the pin resolvers, `register_b3_prompts`); the two pins
  at B2's LOCK Approve; the mock outputs and the lane's per-kind dispatch. P2 — `LOCKED → BIBLE` (the only edge
  B3 touches); the `story_v3.bible` handler and its completion through the shipped `finish_in` with the
  unpinned `plan_episode(1)` continuation; the bible replacement factory in both compositions; the lane
  registration. P3 — the deterministic critic's thirteen rules; the unconditional LLM critic call; the repair
  ladder (1 initial + 2 repairs, fresh generation AND critic `logical_call_id` each); the result's finding
  summary. P4 — the initial tier table, the three triggers at their boundaries, the promotion plan, the
  effective view. P5 — the `story_v3.promote_profile` handler (forces key and `SUPPORTING`, derives `speaks`;
  2 content attempts), its completion with NO #4, its replacement factory.
- **Sessions:** 1 wrote P0, P1, P2's red and a first draft of `bible.py` / `demands.py` it never ran (stopped
  24 Nov 22:51 UTC). 2 corrected that draft and eight test bugs, made P2 green, built P3. 3 built P4 and P5,
  wrote P6's tests and their first red, and started the sweep (stopped 25 Nov 02:07 UTC on a gateway 529 —
  its last batch never started). 4 finished the sweep, added the `BLOCKED (failed)` projection and the
  staging-app route case, and committed P6.
- **How this build records red:** a WIP commit on a scratch branch, made WITHOUT moving HEAD (`GIT_INDEX_FILE` →
  `git read-tree <HEAD>` → `git add <tests>` → `git write-tree` → `git commit-tree -p <previous wip>` →
  `git update-ref`); the final red is always re-run on the FINAL test files against pristine `git archive`
  exports (`/tmp/claude-0/b3-basetemp/head*`).
- **Test runner:** `/tmp/claude-0/b3-work/run2.sh <name> <pytest args…>` (unit `b3-<name>`; log and one-line
  summary per batch) and `sweep3.sh <chain> <spec>` (batches in order; refuses to start while another build
  unit is active).
- **Next — the chain's, not the builder's:** verify (`make lint`, `make contracts-check`, `tests/unit`,
  `tests/integration/pipeline`, `make v3-pilot`, `make pilot`, `tests/integration/v3 tests/contract`), then the
  Codex review. Not run here, per the brief: `make check`, `make pilot`, `make v3-pilot`.

## Status

| Package | What | Commit | State |
|---------|------|--------|-------|
| P0 | the design note + Step 0 (anchors, tail, facts) | — (not committed) | done |
| P1 | step-input pins + the three prompts + the Joey digest + the mock outputs | red `wip/b3-p1-red` (`2c5ce59` → `a0ebc48`) → green `6c2007c` | green |
| P2 | `LOCKED → BIBLE` + the `story_v3.bible` handler + completion through the seam + the replacement retry + lane registration | red `wip/b3-p2-red` (`99ee064`) → final red `wip/b3-p2-red-final` (`8159fad`) → green `aee0779` | green |
| P3 | the deterministic bible critic + the LLM critic pass + the repair loop | red `wip/b3-p3-red` (`6d2b1c4`) → final red `wip/b3-p3-red-final` (`69729d5`) → green `0d93fb8` | green |
| P4 | tiers + promotion | red `wip/b3-p4-red` (`1a5768b`) → final red `wip/b3-p4-red-final` (`4ce5653`) → green `4c2ad00` | green |
| P5 | the `story_v3.promote_profile` handler | red `wip/b3-p5-red` (`6ecde4c`) → final red `wip/b3-p5-red-final` (`fea8e78`) → green `1b1ba86` | green |
| P6 | B-T4 end to end + the composed staging path + the V1-unchanged sweep | red `wip/b3-p6-tests` (`9efb98a`) → final red `wip/b3-p6-red-final` (`28fa36c` → `28a7f3d`) → green `888e25c` | green |
| Fix round (25 Nov) | the Codex review's four BLOCKING findings at `888e25c`, one test per finding (finding 3: the critic and the pure tier functions, one test each) | `46637e0` (tests and fixes in one commit) | green |

## Migration tail re-audit (Step 0; re-read before the P2 commit)

`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -4` at `b5f15a4` and again with
the P2 change staged:
`0080_v3_story_documents.sql`, `0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`,
`0083_v3_episode_story_bindings.sql`. **B1's four; nothing after; B3 adds none.** No NEEDS-RULING
condition met.

**Re-read before the P6 commit (`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -4`):**
the same four — `0080_v3_story_documents.sql`, `0081_v3_generation_rounds.sql`,
`0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql`; nothing after; B3 adds none.

## Contracts line

Read from `make contracts-check`'s own output line after the P1 commit and with the P2 change staged:
`contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK` — unchanged.

Read again before the P6 commit and after it (on `888e25c`'s tree): `contracts 2.19.0: 146 schemas, 118
valid and 190 invalid examples; OK` — unchanged through every B3 commit. (The step inputs' pins are not
generated schemas.)

## Anchor drift (Step 0 sweep at `b5f15a4`)

173 anchors swept by script against the worktree HEAD. **141 exact, 32 misses: 30 real drift — all in
the files B2's fix2 commit (`b5f15a4`) touched — and 2 the sweep's own needle** (the cited lines are
right: `jobs.py:1583` is the `_replacement_factories.get(...)` line; `v3_gates.py:385` is the
`raise NotAvailable(...)` line, its comment at `:383`). The full table is the design note §0; in brief:

| Surface | Brief (`c93e464`) | At base (`b5f15a4`) |
|---|---|---|
| `S/story_v3/lock_gate.py` | `_prompt_ref :264`, `build_b2_gate_registry :279`, `build_b2_decision_service :289` | `:278`, `:293`, `:303` (`_approve :124`, the bible enqueue `:185-211` exact) |
| `S/story_v3/propose.py` | `MAX_CONTENT_ATTEMPTS :64`, `FaultInjected :78`, `build_propose_handler :260`, `_frozen_call :367`, `complete_proposal :387` (hook `:482-483`), `enqueue_proposal_replacement :491`, `retry_failed_proposal :577`, `bind_proposal_replacement :600` | `:73`, `:99`, `:405`, `:519`, `:539` (hook `:634-635`), `:643`, `:729`, `:752` |
| `S/story_v3/prompts_b2.py` | `PROPOSAL_PROMPT_ID :28`, `render_proposal_prompt :176`, `register_b2_prompts :199` | `:34`, `:227`, `:254` |
| `S/pipeline/handlers.py` | `story_gateway :663`, `story_step :664-674`, `story_handler :675-686`, `.gateway :689` | `:671`, `:675-685`, `:686-697`, `:700` |
| `S/pipeline/mocks.py` | `mock_comparator_corpus :67`, `mock_proposal_output :124` | `:70`, `:230` |
| `S/llm/step.py` | `LlmStep :671` (`admission :688`), `ensure :742`, `accept :980` | `:708` (`:725`), `:785`, `:1041` |
| `X/integration/v3/test_story_v3_propose.py` | `_handler_world :111`, `_drive_settled :141`, `_frozen_prompt :180` | `:148`, `:178`, `:217` |
| `S/api/compose.py` | B2's block `:125-171` | `:122-171` |

Everything else exact, including every drift the brief itself listed against `c93e464`
(`runtime.py:350/:426`, the `jobs.py` set, the `v3_tracks.py` set, the `v3_story.py` set,
`compose.py:80/:225`, `review/v3_api.py:97`).

**Line references this report cites from P2 on are at the commit named** (P2 moved: `handlers.py`'s
story lane `:625-724`, `world.py`'s `v3_job_types` `:271`, `compose.py`'s bindings `:141`/`:144`,
`v3_tracks.py`'s `AVAILABLE_PLANNING_EDGES` `:89`).

## The thirteen facts — handling

Each is re-verified at base and pinned in the design note §0's table; summary:

| # | Handling (note §) |
|---|---|
| 1 | two optional pins on `BibleStepInput`, stamped at B2's Approve enqueue (§1); **both refused when missing, before any model call (P2, `bible.py:228`)** |
| 2 | the lane gateway dispatches per call kind on line 1 of the frozen prompt (§3.2) |
| 3 | the critic's presence rule over B1's order validator; tests drive model-VALID bibles (§5) |
| 4 | an in-memory `Finding`; no critic document (§5.1) |
| 5 | both types bound in both compositions; each factory re-reads the failed row for `causation_id` (§8) — **the bible factory landed in P2, the profile factory in P5** |
| 6 | the crash probe is the real fault-enabled handler on a claimed context (§4.6–4.7) — **P2's `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`** |
| 7 | `v3_job_types` and T029 move with each handler — listed rows (§10, §12) — **moved in P2 (two types) and again in P5 (three)** |
| 8 | the A1V10 pins get stronger — a listed row (§12) — **moved in P2** |
| 9 | `story_admission`'s annotation becomes `V3ScopedStepInput`; the callable is otherwise unchanged (§10) |
| 10 | the digest is a module constant inside the registered text, byte-tested against the repo file (§2.5) |
| 11 | the continuation is enqueued unpinned; `PlanEpisodeStepInput` untouched (§4.5) — **P2** |
| 12 | the profile handler reads the current bible and packs and derives `speaks`; no input field needed (§9.1) — **landed, P5** |
| 13 | `register_b3_prompts` at build in both compositions, before any Approve can pin (§2.6, §10) |

## Design-note edits

1. (P0, 24 Nov) v0.1 written.
2. (P1, 24 Nov) note §3.1 — `mock_bible_output` reads the cast briefs' **keys only** (the wire
   profile carries no names; a name lives in the proposal's cast briefs) with the fixed fallbacks
   `lead`, `foil`, `ally`; one ledger debt due 2, escalations 1 and 2; the seam thread is the fixed
   `second-page`. The P0 draft said the mock also read names.
3. (P1, 24 Nov) note §13 — the OB-3 oracle stated as implemented (an autouse fixture over every
   frozen B3 call: the matching pin on the step input, the registered `(prompt_id, version)` and its
   hash, the frozen prompt as a render of exactly that text), and the forge test stated as "the
   template-owned lines are IDENTICAL for adversarial inputs and an honest twin of the same shape".
4. (P2, 24 Nov) note §4.1 step 1 — both pins resolve in the read phase from P2's commit
   (`resolve_bible_prompts`); the critic text is consumed from P3. The P2 missing-pin test is
   parametrized over each pin.
5. (P2, 24 Nov) note §4.2 — the continuity seed's typed entries are rebuilt field by field: a
   contract model is closed (`extra="forbid"`), so the wire's key fields never ride into a typed
   entry; a malformed key is one named error. (The inherited draft spread the wire entry into the
   typed model and would have failed every candidate.)
6. (P2, 24 Nov) note §4.4 — the `Failed` detail's shape (the last attempt's notes, each prefixed
   `attempt 3: `; `jobs` bounds it from the head). The inherited draft cut the detail from the TAIL.
7. (P2, 24 Nov) note §8 — the bible replacement factory re-reads the frozen intake (B2's factory's
   shape).
8. (P2, 24 Nov) note §13 — four oracles the P2 tests pin that the rows left implicit (the
   `LOCKED → BIBLE` advance count; job order by enqueue position; two claims per call; accept counts
   over invocation ids).
9. (P2, 24 Nov) note §17 finding 3 — extended to a tampered pin (a Retry copies it unchanged).
10. (P2, 24 Nov) the note's header: version 0.2.
11. (P3, 25 Nov) note §4.4 — the critic call's own invalid output is an attempt note (`attempt N: the
    critic call ended <outcome>`); the previous-findings block's exact shape and its two
    deterministic bounds (600 characters of evidence, 40 finding lines per earlier attempt).
12. (P3, 25 Nov) note §5.1–§5.2 — `Finding.blocks` fails closed (every severity but MAJOR and MINOR
    blocks); the targets exactly as emitted (c3's index, c7's three places, d2's field); b2 is one
    rule for three shapes; the two rules the handler cannot reach are proved on a `model_construct`
    record.
13. (P3, 25 Nov) note §6, §4.5, §14 — an LLM finding's rule id is namespaced `llm:` only in the
    result summary; `attempts` and `findings` as built; a truncated or malformed critic answer is
    caught by its frozen schema.
14. (P3, 25 Nov) note §13 — three facts of the two-call flow the tests pin (three claims per clean
    attempt; a replayed generation result re-counts a settlement counter; `model_construct`). The P2
    oracle paragraph had landed INSIDE the test-homes table (a P2 formatting slip); it now follows
    the table as a list.
15. (P3, 25 Nov) the note's header: version 0.3.

16. (P4, 25 Nov) note §7 — as built: `TierEntry`'s five fields (the role kind and the demand id
    added); `AppearanceCounts` and the plan are independent of the order the packs arrive in;
    `meets_triggers` exposed; ONLY extras roles are ever planned; `read_promoted_profiles` returns
    the keys that have a profile; the test records' builders named.

17. (P5, 25 Nov) note §9.2 — as built: `role_evidence`'s two rules; the refusals are collected in a
    stated order; the model's voice rule names no field; `named_error` drops pydantic's `Value
    error, ` prefix (a P2 helper, changed in P5 — no earlier test read the prefix).
18. (P5, 25 Nov) note §9.4 — as built: version = current + 1; the job result's four keys; the fault
    hook mirrors the bible's; "no #4" is PROVED with the bible completion as the positive control.
19. (P5, 25 Nov) note §8 — the profile factory is the bible factory's twin (the intake re-read too).
20. (P5, 25 Nov) note §13 — two facts of a composed run the P5 tests pin (the intake's queued
    proposal job; a block's label and value are two lines).
21. (P5, 25 Nov) the note's header: version 0.5.

22. (P6, 25 Nov) note §12 — the staging-app guard pins the WHOLE route set (fifty-three routes, the B2
    head's, read off a pristine export of `b5f15a4`), a stronger form of "the V3 route set is exactly B2's".
23. (P6, 25 Nov) note §13 — the end-to-end file as built: eleven cases (one scripts nothing; one drives the
    staging app's own intake and decision routes; the clause cases script only the model's outputs;
    `B_T4_CLAUSES` pins the mapping), and three oracles its tests pin — (x) the lane gateway's `script` is its
    record cache, so "unscripted" is re-derived per record, never `script == {}`; (y) the composed runtime
    claims the intake's proposal job first, and `run_cycles` / `submit_intake` / `approve_lock` /
    `lock_approve_command` / `staging_app` are the shared real-surface drivers; (z) `BLOCKED (failed)` is A1's
    derived `track_waits` row (`BLOCKED_FAILED` / `failed_terminal`), asserted where a test claims it.
24. (P6, 25 Nov) note §13's L1 and L2 rows name the route-driven and the unscripted cases; note §17 finding 1 —
    the stale-cancelled job projects no wait either (the view has no CANCELLED branch). The note's header:
    version 0.6.

## LOCK-ORDER proposals

**None.** Every B3 transaction is expressed in v1.4.1's existing ranks and guards (note §11). The
bible completion chain runs under the enforce-mode tracer with no LO-1/LO-3/LO-5 event
(`test_lock_order.py::test_b3_bible_completion_chain_conforms_with_no_lo1_or_lo5_event`), with its
negative control beside it (`::test_a_story_document_locked_before_its_scope_track_is_an_lo3_breach`
raises `LO-3` on the tracer). So does the `promote_profile` completion chain (#2a → fence → #5 → the
L27-guarded `CharacterProfile` → the read-back: `::test_b3_profile_completion_chain_conforms_with_no_
lo1_or_lo5_event`), and its "no #4" is proved with a competing transaction that holds the scope's
`seasons` row FOR UPDATE (`::test_b3_profile_completion_never_takes_the_season_row`: the profile
completion finishes under the hold; the bible completion — the probe's positive control — waits on
it). (If a B3 transaction cannot be expressed in them: red test + the
proposed row here.)

## Shared-registry edits

Each strictly additive; landed with its package.

**P1 (`6c2007c`):**

- `S/contracts/v3_story.py` — `BibleStepInput.prompt_ref` and `BibleStepInput.critic_prompt_ref`
  (`:1028-1029`), `PromoteProfileStepInput.prompt_ref` (`:1042`), each `PromptRef | None = None`,
  with their docstrings. Not generated schemas: `make contracts-check` unchanged (146 / 118 / 190).
- `S/story_v3/lock_gate.py` — `_approve`'s bible enqueue stamps both pins (`:212-213`); one comment
  reworded. Nothing else in B2's LOCK Approve moved.
- `S/pipeline/handlers.py` — the story lane's gateway is `AutoSettlingFakeGateway(output_for=
  mock_story_output, request_for=…)` (`:679`); `story_admission`'s annotation is `V3ScopedStepInput`
  (`:658`, fact 9 — the callable is otherwise byte-identical); the lane's comments updated.
- `S/pipeline/world.py` — `register_b3_prompts(db)` at build beside B2's (`:630`).
- `S/pipeline/mocks.py` — the three mock outputs and `mock_story_output` (`:364`, `:497`), the
  marker import, `__all__`.
- `S/api/compose.py` — `register_b3_prompts(db)` under the `_NullDb` guard (`:135`).
- `X/integration/v3/test_v3_lock_decisions.py` — the existing Approve case gains the two pin
  assertions (17 added lines beside the existing case; its QUEUED assertion stays).
- New: `S/story_v3/prompts_b3.py`; `X/integration/v3/test_v3_bible_prompts.py`;
  `X/integration/v3/b3_support.py` (the shared test-helper module, the `guard_inventory.py`
  precedent — imported, never collected).
- **Verified untouched in P1:** `S/story_v3/prompts_b2.py` (B2's registered literals),
  `S/core/jobs.py`, `S/workers/runtime.py`, `S/contracts/v3.py`, `S/contracts/jobs.py`,
  `S/api/serve.py`, `S/review/v3_api.py`, `S/llm/step.py`, `S/testing/fakes/llm_gateway.py`,
  `S/story_v3/propose.py`, `tests/lock_tracer.py`, `microdrama/migrations/` (`git diff --cached
  --quiet` over all of them: empty).

**P2 (`aee0779`):**

- `S/core/v3_tracks.py` — `AVAILABLE_PLANNING_EDGES = {"IDEA": "PROPOSED", "LOCKED": "BIBLE"}`
  (`:89`) and its comment — the only edge B3 touches (`BIBLE → PLANNED` is B5's).
- `S/pipeline/handlers.py` — the story lane registers `story_v3.bible` over the composed
  `story_step` (`:714-722`, `.gateway` seam at `:721`); the lane's header comment updated. B2's
  propose handler, step, gateway and admission are byte-identical.
- `S/pipeline/world.py` — `world.runtime`'s `v3_job_types` declares `{"story_v3.propose",
  "story_v3.bible"} & set(handlers)` (`:271-272`; a listed row, fact 7); `bind_bible_replacement(db,
  jobs)` at build beside B2's (`:641`).
- `S/api/compose.py` — `bind_bible_replacement(db, jobs)` beside B2's (`:144`).
- `X/integration/v3/test_commands.py` — the A1V10 pins (a listed row, fact 8): `:230` asserts
  `{"IDEA": "PROPOSED", "LOCKED": "BIBLE"}`; the unshipped-edge parametrization (`:238`) drops
  `LOCKED → BIBLE` and keeps `BIBLE → PLANNED` and `STORY_LOCKED → CASTING` with its zero-writes
  oracle; `:186`'s machinery parametrization is untouched.
- `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction narrows to the still-handlerless
  three (`{"promote_profile", "plan_episode", "season_critic"}`).
- `X/integration/v3/test_lock_order.py` — two cases appended (the bible completion chain's
  conformance and its LO-3 negative control); nothing existing edited.
- `X/integration/v3/b3_support.py` — grew from 179 to 556 lines (the drive-to-LOCK helper, the
  handler world, the output builders, the enqueue and claim helpers).
- New: `S/story_v3/bible.py` (808 lines), `S/story_v3/demands.py` (71),
  `X/integration/v3/test_story_v3_bible.py` (907).
- **Verified untouched in P2** (`git diff --cached --quiet HEAD -- …`: empty): `S/core/jobs.py`,
  `S/workers/runtime.py`, `S/api/serve.py`, `S/review/v3_api.py`, `S/contracts/v3.py`,
  `S/contracts/jobs.py`, `S/contracts/v3_story.py`, `S/llm/step.py`,
  `S/testing/fakes/llm_gateway.py`, `S/story_v3/propose.py`, `S/story_v3/prompts_b2.py`,
  `S/story_v3/prompts_b3.py` (P1's registered texts byte-identical — the file is not in the diff),
  `S/story_v3/lock_gate.py`, `tests/lock_tracer.py`, `microdrama/migrations/`,
  `X/integration/v3/test_discriminator.py`, `X/integration/v3/test_v3_lock_decisions.py`.

**P3 (`0d93fb8`): none.** P3 touches no shared file and no shared test file: two new files
(`S/story_v3/bible_critic.py`, `X/integration/v3/test_v3_bible_critic.py`) and B3's own
`S/story_v3/bible.py` + `X/integration/v3/test_story_v3_bible.py`. No contract module, no composition
file, no migration. (`git status` at the commit: exactly those four paths.)

**P4 (`4c2ad00`): none in shared code.** No shared source file, no shared test file and no contract
module is touched: `S/story_v3/tiers.py` and `X/integration/v3/test_v3_tiers.py` are new, and
B3's own `X/integration/v3/b3_support.py` grew by 292 lines (the real pack, promoted-profile,
record-save and scope builders the P4, P5 and P6 tests read). (`git status` at the commit: exactly
those three paths; `git diff --cached --quiet HEAD -- <every other src path>` empty.)

**P5 (`1b1ba86`):**

- `S/pipeline/handlers.py` — the story lane registers `story_v3.promote_profile` over the composed
  `story_step` (`:728-736`, `.gateway` seam at `:735`). B2's and B3's earlier lane code is unchanged.
- `S/pipeline/world.py` — `world.runtime`'s `v3_job_types` declares `{"story_v3.propose",
  "story_v3.bible", "story_v3.promote_profile"} & set(handlers)` (`:271-280`; a listed row, fact
  7); `bind_profile_replacement(db, jobs)` at build (`:649`).
- `S/api/compose.py` — `bind_profile_replacement(db, jobs)` (`:147`).
- `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction narrows to the still-handlerless
  two (`{"plan_episode", "season_critic"}`) — a listed row.
- `X/integration/v3/test_lock_order.py` — two cases appended (the profile completion chain's
  conformance; the "no #4" probe with the bible completion as its positive control).
- `X/integration/v3/b3_support.py` — grew to 1017 lines (the promotable-scope, profile-job,
  profile-world, output and call helpers the P5 and P6 tests read).
- **B3's own files edited (not shared registries, listed for completeness):** `S/story_v3/bible.py` —
  four private helpers made public for the profile handler (`named_error`, `history_lines`,
  `resealed`, `CANDIDATE_T0`) and `named_error` drops pydantic's `Value error, ` prefix;
  `S/story_v3/tiers.py` — the `BACKGROUND` constant.
- New: `S/story_v3/promote_profile.py` (579 lines), `X/integration/v3/test_story_v3_promote_profile.py`
  (855).
- **Verified untouched in P5** (`git diff --cached --quiet HEAD -- …`: empty): `S/core/jobs.py`,
  `S/workers/runtime.py`, `S/api/serve.py`, `S/review/v3_api.py`, `S/contracts/` (every module),
  `S/llm/step.py`, `S/testing/fakes/llm_gateway.py`, `S/story_v3/propose.py`, `prompts_b2.py`,
  `prompts_b3.py`, `lock_gate.py`, `bible_critic.py`, `demands.py`, `S/pipeline/mocks.py`,
  `tests/lock_tracer.py`, `microdrama/migrations/`, `test_discriminator.py`,
  `test_v3_lock_decisions.py`.

**P6 (`888e25c`): none in shared code — no source file, no contract module, no migration.** Five test paths:

- `X/unit/api/test_serve_entries.py` (the one shared test file the brief names) — one case appended,
  `::test_the_staging_apps_route_set_is_exactly_b2s` (`:369`), with the frozen `B2_HEAD_ROUTES` constant
  (`:309`, fifty-three `(method, path)` pairs read off a pristine export of the B2 head). B2's own case
  (`:270`) is untouched.
- `X/integration/v3/test_b3_end_to_end.py` — new (11 cases).
- `X/integration/v3/b3_support.py` (B3's own helper module) — `lock_scope` is now built from `submit_intake`
  (`:315`) and `approve_lock` (`:380`) over `lock_approve_command` (`:340`), with its behaviour for the
  handler tests unchanged; added `run_cycles` (`:329`), `TERMINAL` (`:312`), `planning_waits` +
  `BLOCKED_FAILED` (`:235-238`) and `staging_app` (`:396`).
- B3's own earlier test files (not shared registries): `test_story_v3_bible.py` — three cases gain the
  `BLOCKED (failed)` projection line (`:1009`, `:1025`, `:1219`); `test_story_v3_promote_profile.py` — one
  (`:383`).
- **Verified untouched in P6** (`git diff --stat b5f15a4 HEAD -- …`: empty): every `S/` path,
  `microdrama/migrations/`, `microdrama/contracts/`, `tests/lock_tracer.py`, `test_discriminator.py`,
  `test_commands.py`, `test_v3_lock_decisions.py`, `test_pipeline_world.py`, `test_lock_order.py`.

## Red/green lines

### P1 — `test_v3_bible_prompts.py` + `test_v3_lock_decisions.py`

**Red (the tests as they ship, against a pristine `git archive b5f15a4` export of `src`:
`-o pythonpath=/tmp/claude-0/b3-basetemp/head/microdrama/src`): `20 failed, 10 passed in 23.12s`.**
WIP commit `refs/heads/wip/b3-p1-red` (`2c5ce59` → `a0ebc48`; HEAD never moved).

- 18 fail because the module does not exist at base — `ImportError: cannot import name 'prompts_b3'
  from 'microdrama.story_v3'` (11) and `cannot import name 'mock_story_output' | 'mock_bible_output' |
  'mock_bible_critic_output' | 'mock_promoted_profile_output' from 'microdrama.pipeline.mocks'` (5),
  `ModuleNotFoundError: No module named 'microdrama.story_v3.prompts_b3'` (2). Inherent to a new
  module; every path in the tracebacks is the export's `src`.
- **3 fail on the fact itself (behavioural):**
  - `test_v3_bible_prompts.py::test_the_composed_story_gateway_dispatches_by_call_kind` —
    `AssertionError: the lane answered a bible call with a proposal: the gateway does not dispatch by
    call kind` / `{'proposals'} == {'bible', 'seam'}` (fact 2).
  - `test_v3_bible_prompts.py::test_bible_and_profile_step_inputs_still_validate_without_a_pin` —
    `AttributeError: 'BibleStepInput' object has no attribute 'prompt_ref'`.
  - `test_v3_lock_decisions.py::test_approve_locks_the_scope_and_enqueues_the_bible_queued` — the
    same `AttributeError`: the Approve stamped no pin.
- The 10 that pass on the base are `test_v3_lock_decisions.py`'s other cases (no B3 surface in them).

**Green (on `6c2007c`): `30 passed in 24.50s`** — the same two files.

**Re-run list (green on `6c2007c`):** `test_story_v3_propose.py test_v3_bible_prompts.py
test_v3_llm_prompts.py test_v3_lock_decisions.py test_v3_pilot.py` — `64 passed in 84.92s`;
`tests/unit/pipeline` — `136 passed in 43.70s`; `tests/unit/api tests/unit/workers` — `79 passed in
52.81s`. `make lint` — `ruff check` "All checks passed!", `ruff format --check` "757 files already
formatted". `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
examples; OK" (before and after the commit).

### P2 — `test_story_v3_bible.py` + `test_commands.py` + `test_lock_order.py` + `test_pipeline_world.py`

**Red, first record (session 1, the tests before any P2 code, against the pristine export of the P1
head `6c2007c`): `21 failed, 3 passed in 39.17s`** (`test_story_v3_bible.py` + the two shared
files' selections) and **`1 failed in 5.70s`** (`tests/unit/pipeline/test_pipeline_world.py`).
WIP commit `refs/heads/wip/b3-p2-red` (`99ee064`; HEAD never moved).

**Red, FINAL (session 2 — the test files as they SHIP, after the corrections below, against a fresh
pristine export of `6c2007c` — `git archive 6c2007c microdrama/src microdrama/migrations
microdrama/contracts microdrama/deployment microdrama/evidence` into
`/tmp/claude-0/b3-basetemp/head-p2b`, run with `-o pythonpath=…/head-p2b/microdrama/src`):**

- `tests/integration/v3/test_commands.py tests/integration/v3/test_lock_order.py
  tests/integration/v3/test_story_v3_bible.py -k "a1v10 or b3 or lo3 or test_"` — **`22 failed, 68
  passed in 117.32s`**. The 22: all 20 of `test_story_v3_bible.py`,
  `test_commands.py::test_a1v10_no_plain_planning_edge_is_available_in_a1`,
  `test_lock_order.py::test_b3_bible_completion_chain_conforms_with_no_lo1_or_lo5_event`. The 68 that
  pass on the P1 tree are the two shared files' pre-existing cases (no B3 surface) and the LO-3
  negative control (a B1-store control that holds on any tree by design).
- `tests/unit/pipeline/test_pipeline_world.py` — **`1 failed, 4 passed in 7.99s`**
  (`::test_every_job_spec_has_exactly_one_handler`, T029).
- The reasons: 18 × `ModuleNotFoundError: No module named 'microdrama.story_v3.bible'` and 1 ×
  `'microdrama.story_v3.demands'` (inherent to the new modules; every traceback path is the export's
  `src`); **3 behavioural** — `test_commands.py`'s pin `assert {'IDEA': 'PROPOSED'} == {'IDEA':
  'PROPOSED', 'LOCKED': 'BIBLE'}` (the edge is not activated), `test_story_v3_bible.py::
  test_the_composed_story_step_fences_a_bible_repair_attempt_on_stale_content` `KeyError:
  'story_v3.bible'` (no handler in the lane), `::test_the_bible_job_becomes_claimable_once_its_
  handler_is_registered` `assert 'story_v3.bible' in frozenset({'story_v3.propose'})` (the runtime
  does not declare the type); and T029's `Extra items in the right set: 'story_v3.bible'`.
- WIP commit `refs/heads/wip/b3-p2-red-final` (`8159fad`, parent `99ee064`: the five final test files
  on `6c2007c`'s tree, no P2 code; HEAD never moved).

**Green (on `aee0779`'s tree):**

- `tests/integration/v3/test_story_v3_bible.py` — **`20 passed in 51.31s`**.
- `tests/integration/v3/test_b2_end_to_end.py tests/integration/v3/test_commands.py
  tests/integration/v3/test_completion_seam.py tests/integration/v3/test_runtime_lanes.py` — **`58
  passed in 126.91s`**.
- `tests/integration/v3/test_story_v3_bible.py tests/integration/v3/test_story_v3_claim_availability.py
  tests/integration/v3/test_story_v3_propose.py tests/integration/v3/test_v3_bible_prompts.py
  tests/integration/v3/test_v3_lock_decisions.py tests/integration/v3/test_v3_reopen_gate.py` —
  **`100 passed in 123.40s`**.
- `tests/integration/v3/test_lock_order.py -k "b3 or lo3 or seam or lo1"` — **`4 passed, 32
  deselected in 9.58s`**.
- `tests/unit/pipeline tests/unit/workers` — **`182 passed in 77.86s`**.
- `make lint` — `ruff check` "All checks passed!", `ruff format --check` "760 files already
  formatted". `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
  examples; OK".

### P2 test corrections (before the first green — recorded, not hidden)

Session 1 wrote P2's tests and never ran them against code. Session 2's first run was `11 failed, 9
passed`; each failure was traced to its cause. Eight were test bugs — each corrected so the test
exercises exactly what its docstring claims (none weakened; the final red above is on the corrected
files):

1. `b3_support.events` ordered by `occurred_at, id` — `domain_events` has no `id` column (it has
   `event_id`, `sequence`, `global_position`). Now `ORDER BY global_position` (append order; the fake
   clock gives several events one `occurred_at`).
2. `bible_jobs` / `_plan_jobs` ordered by `(created_at, id)`: the fake clock gives the Approve's job
   and a test's own enqueue the same `created_at`, and a uuid tiebreak is random, so `[-1]` could read
   the Approve's CANCELLED job. Now by enqueue position (the append position of each job's first
   domain event).
3. The name-lock test's `WorkerDeployment` declared no `v3_job_types`, so the runtime refused the V3
   job (`WORKFLOW_MISMATCH`) before the handler ever ran. It now declares `{"story_v3.bible"}`.
4. The round-2 test passed `round_no=2`; `BibleStepInput`'s field is `round`. Now `round=2`.
5. The claim-flip test's loop stopped at the first non-QUEUED status — `WAITING_EXTERNAL` after the
   submit. It now loops to a terminal status (a call takes two claims).
6. `accept_count` compared logical call ids against the fake's records, which hold invocation ids
   (A0's uuid5). Now over invocation ids.
7. "exactly one `track.advanced`" counted the scope's whole history: the real path to LOCKED (intake
   → propose → Approve) has already written `IDEA → PROPOSED` and `PROPOSED → LOCKED`. The oracle is
   now exactly one **`LOCKED → BIBLE`** advance (and none, in the refusal cases).
8. The missing-pin test covered `prompt_ref` only; it is now parametrized over both pins
   (`prompt_ref`, `critic_prompt_ref`) — stronger, and the note's §4.1 step 1.

The other three failures were the same test bugs reached through different tests. No implementation
defect surfaced in that run beyond the inherited draft's two (design-note edits 5 and 6), which the
run's first failure exposed: the seed's wire keys riding into a closed model would have refused
every candidate.

### P3 — `test_v3_bible_critic.py` (new) + `test_story_v3_bible.py` (extended)

**Red, first record (the tests before any P3 code, against the worktree's `src` = the P2 tree
`aee0779`): `78 failed, 15 passed in 67.63s`.** WIP commit `refs/heads/wip/b3-p3-red` (`6d2b1c4`,
parent `8159fad`; HEAD never moved).

**Red, FINAL (the test files as they SHIP, against a fresh pristine export of `aee0779` —
`/tmp/claude-0/b3-basetemp/head-p3b`, `-o pythonpath=…/head-p3b/microdrama/src`):**

- `tests/integration/v3/test_story_v3_bible.py tests/integration/v3/test_v3_bible_critic.py` — **`78
  failed, 15 passed in 68.30s`**.
- All 66 cases of `test_v3_bible_critic.py` fail with `ModuleNotFoundError: No module named
  'microdrama.story_v3.bible_critic'` — inherent to the new module (the import sits at the point of
  use, so each case builds its real sealed records first; every traceback path is the export's `src`).
- **12 of `test_story_v3_bible.py` fail behaviourally** — the 7 new P3 cases and the 5 P2 cases
  re-pinned to the two-call flow: the happy path's result has no `attempts`/`findings`
  (`KeyError: 'attempts'`); the crash test raises `FaultInjected` where the critic call was expected
  (no critic call exists); the stale-fence and name-lock tests find no critic record
  (`KeyError: '<critic invocation>'`); the pinned-version test finds no frozen critic call
  (`AssertionError: no frozen call story-v3-bible-critic:…:a1`); a `[TBD]` literal in a render-required
  field completes the job on attempt 1 (`'SUCCEEDED' == 'FAILED'`, `KeyError: 'attempts'`); no repair
  attempt is ever frozen for a critical (`no frozen call story-v3-bible:…:a2`,
  `IndexError: list index out of range`).
- The 15 that pass on the P2 tree are the P2 cases whose two-call scripting is inert there (the job
  completes without the critic: the stamps and the pinned-render cases) and the cases that never
  reach completion.
- WIP commit `refs/heads/wip/b3-p3-red-final` (`69729d5`, parent `6d2b1c4`: the two final test files
  on `aee0779`'s tree, no P3 code; HEAD never moved).

**Green (on `0d93fb8`'s tree):**

- `tests/integration/v3/test_story_v3_bible.py tests/integration/v3/test_v3_bible_critic.py` — **`93
  passed in 74.40s`** (27 + 66).
- P3's re-run list, `tests/integration/v3/test_v3_bible_prompts.py
  tests/integration/v3/test_v3_llm_prompts.py` — **`24 passed in 12.79s`**.
- The P2 regression list again: `test_b2_end_to_end.py test_commands.py test_completion_seam.py
  test_runtime_lanes.py` — **`58 passed in 122.78s`**; `test_story_v3_bible.py
  test_story_v3_claim_availability.py test_story_v3_propose.py test_v3_bible_critic.py
  test_v3_bible_prompts.py test_v3_lock_decisions.py test_v3_reopen_gate.py` — **`173 passed in
  148.04s`**; `test_lock_order.py -k "b3 or lo3 or seam or lo1"` — **`4 passed, 32 deselected in
  9.35s`**; `tests/unit/pipeline tests/unit/workers` — **`182 passed in 81.33s`**.
- `make lint` — `ruff check` "All checks passed!", `ruff format --check` "762 files already
  formatted". `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
  examples; OK".

**One P2 test corrected in P3 (the first green run: `1 failed, 92 passed`):** the name-lock test's
step wrapper counted settled `ensure` calls ("lose the lock after the 2nd") — but every later claim
REPLAYS the generation result as a settled call, so the loss fired on the critic call's poll, at the
step's own `lease_guard`, before the completion ran. The wrapper now keys on the CRITIC call's own
settlement, and the test asserts the refusal came through `finish_in` and no earlier guarded mutation
(`lease_guard`) fired — a tighter statement of lesson L5 than before.

### P4 — `test_v3_tiers.py` (new)

**Red, first record (the tests before any P4 code, against the worktree's `src` = the P3 tree):
`18 failed, 2 errors in 9.46s`.** The 18: `ModuleNotFoundError: No module named
'microdrama.story_v3.tiers'` (inherent to the new module — the import sits at the point of use, so
each case builds its real bible and packs first). The 2 errors were a test bug, corrected before
any P4 code existed: the two store cases take the `world` fixture, which each test file defines for
itself — the file now defines it. Re-run: `20 failed in 10.92s`, all the one reason. WIP commit
`refs/heads/wip/b3-p4-red` (`1a5768b`, parent `69729d5`; HEAD never moved).

**Red, FINAL (the test files as they SHIP, against a fresh pristine export of `0d93fb8` —
`/tmp/claude-0/b3-basetemp/head-p4b`, `-o pythonpath=…/head-p4b/microdrama/src`):
`tests/integration/v3/test_v3_tiers.py` — `20 failed in 13.99s`**, every one
`ModuleNotFoundError: No module named 'microdrama.story_v3.tiers'` (every traceback path is the
export's `src`). WIP commit `refs/heads/wip/b3-p4-red-final` (`4ce5653`, parent `1a5768b`: the two
final test files on `0d93fb8`'s tree, no P4 code; HEAD never moved).

**Green (on `4c2ad00`'s tree):** `tests/integration/v3/test_v3_tiers.py` — **`20 passed in 9.74s`**.
`make lint` — `ruff check` "All checks passed!", `ruff format --check` "764 files already
formatted". `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
examples; OK". (P4 touches no composition, handler or shared file; the regression lists run with
P5's commit and in the end-of-build suites.)

### P5 — `test_story_v3_promote_profile.py` (new) + `test_lock_order.py` (extended) + T029

**Red, first record (the tests before any P5 code, against the worktree's `src` = the P4 tree):
`25 failed in 35.41s`** (`test_story_v3_promote_profile.py`), **`2 failed, 36 deselected in
9.80s`** (`test_lock_order.py -k b3_profile`), **`1 failed, 4 passed`** (T029). WIP commit
`refs/heads/wip/b3-p5-red` (`6ecde4c`, parent `4ce5653`; HEAD never moved).

**Red, FINAL (the test files as they SHIP, against a fresh pristine export of `4c2ad00` —
`/tmp/claude-0/b3-basetemp/head-p5b`, `-o pythonpath=…/head-p5b/microdrama/src`):**

- `tests/integration/v3/test_story_v3_promote_profile.py` — **`25 failed in 38.54s`**: 23 ×
  `ModuleNotFoundError: No module named 'microdrama.story_v3.promote_profile'` (inherent to the new
  module — the import sits at the point of use, so every case first builds its real scope, persists
  its bible and packs, and enqueues a pinned profile job through the real registry); **2
  behavioural** — `::test_the_composed_story_step_fences_a_profile_repair_attempt_on_stale_content`
  `KeyError: 'story_v3.promote_profile'` (no handler in the composed lane) and
  `::test_the_profile_job_is_served_by_the_composed_lane` `assert 'story_v3.promote_profile' in
  frozenset({'story_v3.bible', 'story_v3.propose'})` (the runtime does not declare the type).
- `tests/integration/v3/test_lock_order.py -k "b3_profile"` — **`2 failed, 36 deselected in 8.81s`**
  (the module absent).
- `tests/unit/pipeline/test_pipeline_world.py` — **`1 failed, 4 passed in 9.59s`** (T029: `Extra
  items in the right set: 'story_v3.promote_profile'`).
- WIP commit `refs/heads/wip/b3-p5-red-final` (`fea8e78`, parent `6ecde4c`: the four final test files
  on `4c2ad00`'s tree, no P5 code; HEAD never moved).

**Green (on `1b1ba86`'s tree):**

- `tests/integration/v3/test_story_v3_promote_profile.py` — **`25 passed in 49.60s`**.
- `tests/integration/v3/test_lock_order.py -k "b3 or lo3 or seam or lo1"` — **`6 passed, 32
  deselected in 15.55s`** (the two B3 profile cases included).
- P5's re-run list: `tests/unit/pipeline tests/unit/workers tests/unit/api` — **`215 passed in
  95.49s`**; `test_b2_end_to_end.py test_commands.py test_completion_seam.py test_runtime_lanes.py` —
  **`58 passed in 130.40s`**.
- Every B3 handler and shared-file suite: `test_story_v3_bible.py test_story_v3_claim_availability.py
  test_story_v3_propose.py test_story_v3_promote_profile.py test_v3_bible_critic.py
  test_v3_bible_prompts.py test_v3_lock_decisions.py test_v3_reopen_gate.py test_v3_tiers.py` —
  **`218 passed in 195.19s`**; `test_v3_llm_prompts.py` — **`5 passed in 7.38s`**.
- `make lint` — `ruff check` "All checks passed!", `ruff format --check` "766 files already
  formatted". `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid
  examples; OK".

**What the first run found (recorded, not hidden).** `10 failed, 15 passed`: one implementation
defect — the replacement factory passed `character_key` POSITIONALLY to `story_v3_logical_work_id`
(it is keyword-only), a `TypeError` on every retry (fixed in the implementation); and test bugs:
`frozen_profile_calls` compared a LIKE pattern with `=`; `invalid_profile_output()` defaulted to a
speaking wire on silent scopes; the crash test's direct `claim` took the scope's QUEUED proposal job
(the intake's) instead of the profile job — it now passes `handler_job_types`; the two composed-lane
tests claimed that proposal job first — they now cancel it before the first cycle; a prompt assertion
looked for a `label: value` line where the render puts the label and the value on two lines. The next
run (`1 failed, 24 passed`) was the voice rule's expected line: the model's own validator is
model-level, so its named line carries no field (`profile: a speaking character requires a voice
descriptor`) — the test had invented a `profile.voice_descriptor:` location. The lock-order helper
carried the same positional-argument mistake. All corrected before green.

### P6 — `test_b3_end_to_end.py` (new, 11 cases) + `test_serve_entries.py` (one case) + the `BLOCKED (failed)` projection (4 handler cases)

**Red, first record (session 3, 01:36 UTC — the e2e file as `wip/b3-p6-tests` `9efb98a` carried it, then
10 cases):** at the P1 head `6c2007c` — `10 failed in 17.27s`; at the P4 head `4c2ad00` — `6 failed, 4 passed
in 30.29s`; the serve guard on the base — `15 passed in 14.02s`. The same shape as the final record below.

**Red, FINAL (session 4 — the five files as they SHIP, run against the same pristine exports with
`-o pythonpath=<export>/microdrama/src`; WIP commits `refs/heads/wip/b3-p6-red-final` `28a7f3d` ← `28fa36c` ←
`9efb98a`: the five test files on `1b1ba86`'s tree, no production code; HEAD never moved):**

- `tests/integration/v3/test_b3_end_to_end.py`
  - at the P1 head `6c2007c` (`head-p2b`; no handler, no tiers): **`11 failed in 17.59s`** — 5 × `KeyError:
    'story_v3.bible'` (no bible handler in the composed lane), 4 × `ModuleNotFoundError: No module named
    'microdrama.story_v3.tiers'`, 1 × `…story_v3.demands`, 1 × `…story_v3.bible` (the mapping test: the named
    tests do not exist yet).
  - at the P2 head `aee0779` (`head-p3b`; the handler without its critics): **`9 failed, 2 passed in 20.23s` —
    behavioural.** `::test_b_t4_a_tbd_in_a_render_required_field_blocks_after_one_initial_and_two_repairs` and
    `::test_a_failed_bible_job_retried_through_retry_failed_completes` — `assert 'SUCCEEDED' == 'FAILED'` (a
    `[TBD]` in a render-required field was accepted); `::test_b_t4_bible_sections_in_joey_order` — `KeyError:
    'attempts'` (a bible missing two sections was accepted first time); `::test_the_composed_worker_completes_
    the_bible_and_queues_episode_one` — the handler set (`'story_v3.promote_profile'` extra); the five tier
    cases — `No module named 'microdrama.story_v3.tiers'`. The two that pass at P2 are the route-driven case
    (P2's shipped behaviour, end to end) and the mapping test.
  - at the P4 head `4c2ad00` (`head-p5b`; no profile handler): **`6 failed, 5 passed in 30.59s` —
    behavioural.** The five tier cases: `the composed worker did not reach the expected state in 12 cycles` (in
    `_promote`: the profile jobs stay QUEUED — no composed `story_v3.promote_profile` handler before P5); the
    unscripted case: the handler set.
- `tests/unit/api/test_serve_entries.py` on the base `b5f15a4`: **`15 passed in 13.69s`** — the route guard is
  green on the tree B3 started from, by design. Its frozen set was READ off that tree: one throwaway route
  dump (never committed) run against the pristine base export and against the worktree gave byte-identical
  files — 53 routes, 22 of them V3 (`routes-base.txt` / `routes-now.txt` in `/tmp/claude-0/b3-work/`, re-compared
  before the P6 commit: `cmp` identical).
- The projection lines (guards on A1's derivation, appended to cases that were already red where their
  behaviour was absent): `test_story_v3_bible.py -k "three_attempts_with_criticals or truncated_generation or
  three_invalid_outputs"` at the P2 head — **`1 failed, 2 passed, 24 deselected in 14.77s`** (the critic case is
  red there, `assert ('SUCCEEDED' == 'FAILED')`; the two P2 cases are green with their new line);
  `test_story_v3_promote_profile.py -k two_invalid_attempts_fail_the_job` at the P4 head — **`1 failed, 24
  deselected in 8.77s`** (`No module named 'microdrama.story_v3.promote_profile'`). The new line itself cannot
  be red on a tree where the job already fails as its case asserts; its sensitivity is the pair inside the e2e
  file — the same helper reads `BLOCKED_FAILED` / `failed_terminal` for the blocked scope and `[]` once the
  Retry's replacement has succeeded.

**Green (on the P6 tree):**

- `tests/integration/v3/test_b3_end_to_end.py tests/integration/v3/test_story_v3_bible.py
  tests/integration/v3/test_story_v3_promote_profile.py` (alphabetical) — **`63 passed in 146.70s`** (`p6-green-
  final.log`: 11 + 27 + 25). Session 4's first run of the three, before the route case existed — `62 passed in
  133.71s`; every added assertion was green on its first run.
- `tests/unit/api/test_serve_entries.py` — **`15 passed`** (in the sweep's `s-u1`, and on the base export).
- `make lint` — `ruff check` "All checks passed!", `ruff format --check` "767 files already formatted".
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK" (both read
  from their own output lines, before the P6 commit).

**What P6 added, and why (recorded, not hidden):** (1) four docstrings in P2/P3/P5's handler tests said "the
track projects `BLOCKED (failed)`" while the cases asserted only the job's `FAILED` status — the projection is
A1's derived `track_waits` row and is now asserted (`b3_support.planning_waits`). (2) "the real decision
route" was driven at the service (`world.v3_decision.decide`, B2's precedent); P6 now also drives the staging
APP's own routes (`serve._build_app(world)`: `POST /v3/intake`, then `POST …/gates/SEASON_CONCEPT/decision`)
in `::test_the_staging_apps_own_routes_carry_the_intake_and_the_lock_approve`, so the composed staging path is
exercised literally: the app serves the owner's two commands, the worker's own two calls serve the jobs.

## B-T4 clause → test mapping

Every B-T4 clause, each naming its file and cases (the rule-level cases from P2–P5, then its end-to-end
proof in P6). `test_b3_end_to_end.py::B_T4_CLAUSES` pins the same table in code
(`::test_b_t4_every_clause_is_mapped_to_a_named_test`: the brief's seven clauses, each with a case in that
file, every named test present in its module).

| B-T4 clause | Package | Tests (`file :: case`) |
|---|---|---|
| Bible sections in Joey order | P3, end to end P6 | the rule: `test_v3_bible_critic.py::test_each_missing_free_text_section_is_critical[<each of the 13>]`, `::test_several_missing_sections_are_one_finding_naming_each_in_joey_order`, `::test_sections_out_of_joey_order_are_critical_even_when_no_validator_ran`, `::test_a_clean_bible_has_no_findings`; the repair: `test_story_v3_bible.py::test_a_critical_from_the_deterministic_critic_repairs_without_an_llm_critic_call`; **end to end: `test_b3_end_to_end.py::test_b_t4_bible_sections_in_joey_order`** — a model-VALID candidate without `thesis` and `camera_package` is repaired through the composed worker; the persisted bible carries all thirteen in the Joey order; the repair prompt names both |
| a `[TBD]` in a render-required field → CRITICAL → repair → `BLOCKED (failed)` after 1 initial + 2 repair rounds (C-N9) | P3 (rule + ladder) on P2's handler, end to end P6 | the rule: `test_v3_bible_critic.py::test_a_declared_tbd_in_a_render_required_field_is_critical[<5 paths>]`, `::test_a_literal_tbd_in_each_structured_render_required_field_is_critical[<light_language, visual_lock, 7 voice fields>]`, `::test_a_declared_tbd_elsewhere_does_not_block[<9>]`, `::test_a_literal_tbd_elsewhere_does_not_block`; the repair: `test_story_v3_bible.py::test_a_critical_from_the_deterministic_critic_repairs_without_an_llm_critic_call`; the ladder: `::test_three_attempts_with_criticals_fail_the_job_and_write_nothing`, `::test_three_invalid_outputs_fail_the_job_and_write_nothing`, `::test_a_truncated_generation_output_is_an_invalid_content_attempt` — each ends on the job `FAILED`, no document, planning `LOCKED`, nothing enqueued **and the `BLOCKED (failed)` wait**; **end to end: `test_b3_end_to_end.py::test_b_t4_a_tbd_in_a_render_required_field_blocks_after_one_initial_and_two_repairs`** (three generation `logical_call_id`s, no critic call — the deterministic critic refused each candidate; `FAILED` `BIBLE_INVALID`; no document; planning `LOCKED`; nothing enqueued; the scope's one wait is `BLOCKED_FAILED` / `failed_terminal` naming the job) and `::test_a_failed_bible_job_retried_through_retry_failed_completes` (the operator's way out: the replacement's success clears the wait) |
| tier promotion: appears in ≥2 episodes | P4, end to end P6 | `test_v3_tiers.py::test_an_extras_role_in_exactly_one_episode_stays_extra_and_in_two_is_planned` (one episode → no entry, the table reads `EXTRA`; two → one entry with `TWO_EPISODES`, episodes `(1, 2)`; once its profile exists the table reads `SUPPORTING` / `profile`), `::test_background_in_five_scenes_stays_extra` (a `BACKGROUND` appearance in a second episode promotes by episodes); **end to end: `test_b3_end_to_end.py::test_b_t4_appears_in_two_episodes_promotes`** (the plan over the PERSISTED bible and packs: triggers `(TWO_EPISODES,)`, episodes `(1, 2)`; one job → one `CharacterProfile` at `character:<scope>:market-crowd`, tier `SUPPORTING`, no voice descriptor — the role never speaks) |
| tier promotion: has any line | P4, end to end P6 | `test_v3_tiers.py::test_one_line_promotes_an_extras_role_on_or_off_screen[False\|True]` (`HAS_LINE`, `lines == 1`, `speaks`), `::test_an_off_screen_only_speaker_is_always_at_least_supporting` (N22); **end to end: `test_b3_end_to_end.py::test_b_t4_has_any_line_promotes`** (triggers `(HAS_LINE,)`, `lines == 1`, `speaks` True; the profile carries its voice descriptor) |
| tier promotion: framed `RECOGNISABLE` in ≥2 scenes | P4, end to end P6 | `test_v3_tiers.py::test_recognisable_in_one_scene_stays_extra_and_in_two_scenes_is_planned[one episode\|two episodes]` (two scenes → `TWO_RECOGNISABLE_SCENES` with `(episode, scene)` pairs), `::test_recognisable_in_only_one_scene_stays_extra_however_often_it_is_listed` (once per scene), `::test_background_in_five_scenes_stays_extra` (`BACKGROUND` in five scenes of ONE episode → no entry); **end to end: `test_b3_end_to_end.py::test_b_t4_recognisable_in_two_scenes_promotes`** (two scenes of ONE episode: triggers `(TWO_RECOGNISABLE_SCENES,)`, `recognisable_scenes == ((1, "scene-1"), (1, "scene-2"))`) |
| an off-screen speaker is always at least `SUPPORTING` (N22) | P4, end to end P6 | `test_v3_tiers.py::test_an_off_screen_only_speaker_is_always_at_least_supporting` (an off-screen line is a line → `HAS_LINE` → planned; with its profile the table reads `SUPPORTING`); **end to end: `test_b3_end_to_end.py::test_b_t4_an_off_screen_speaker_is_at_least_supporting`** (the role is in NO scene's visible cast — read back from the store — yet triggers `(TWO_EPISODES, HAS_LINE)`; its profile reads `SUPPORTING` with a voice descriptor) |
| an extras-role speaker (C-M13b) — promoted, one profile to generate | P4 + P5, end to end P6 | P4: `test_v3_tiers.py::test_an_extras_role_speaker_is_promoted_with_a_profile_to_generate` (ONE entry: `role_kind` `EXTRAS_ROLE`, the role's `EXTRAS_ROLE` demand id, `speaks` True, all three triggers in their fixed order), `::test_one_plan_entry_per_promoted_role_in_the_bibles_declaration_order`, `::test_a_second_run_plans_nothing_already_promoted`; P5: `test_story_v3_promote_profile.py::test_the_promoted_profile_completes_through_the_seam` (one job → one `CharacterProfile` at `character:<scope>:<key>`, tier `SUPPORTING`), `::test_speaks_is_derived_from_the_packs_both_ways[True]` (a speaking role's profile carries its voice descriptor); **end to end: `test_b3_end_to_end.py::test_b_t4_an_extras_role_speaker_is_promoted_with_one_profile_to_generate`** (every trigger fires: `(TWO_EPISODES, HAS_LINE, TWO_RECOGNISABLE_SCENES)`, `lines == 3`; ONE plan entry → ONE job → ONE profile document; exactly one `job.succeeded`) |
| every clause end to end, the mapping complete | P6 | `test_b3_end_to_end.py::test_b_t4_every_clause_is_mapped_to_a_named_test` (the mapping pin) + this table; the whole path with no scripting: `::test_the_composed_worker_completes_the_bible_and_queues_episode_one`; the staging app's own routes: `::test_the_staging_apps_own_routes_carry_the_intake_and_the_lock_approve`; the staging app adds no route: `X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s` |

**§11's B3 row, the seam half — "bible completion plus continuation run through the D5 seam":**
`test_story_v3_bible.py::test_the_bible_completes_through_the_seam_and_queues_episode_one` (one bible
version, one seam version, planning `BIBLE`, exactly one `plan_episode(1)` QUEUED with its stamps,
exactly one `job.succeeded`, `COMPLETED_IN_TX` so the runtime never finishes again, no gate opened),
`::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`,
`::test_a_bible_completion_past_round_one_advances_nothing_and_enqueues_nothing`,
`test_lock_order.py::test_b3_bible_completion_chain_conforms_with_no_lo1_or_lo5_event`; and through the
composed staging worker, unscripted (P6): `test_b3_end_to_end.py::test_the_composed_worker_completes_the_bible_and_queues_episode_one`.

## Lessons L1–L11

(each check's test; "—" where it does not apply)

| # | B3's check | Proof (package) |
|---|---|---|
| L1 | no route, no command; the handlers served where the staging worker composes them | `X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s` (**P6**: the staging app's WHOLE route set equals the shipped B2 head's — fifty-three routes, twenty-two of them V3, nothing for the bible, the critic, a tier, a promotion or a profile); `test_b3_end_to_end.py::test_the_staging_apps_own_routes_carry_the_intake_and_the_lock_approve` (**P6**: the staging app `serve._build_app(world)` serves the intake and the LOCK Approve over the world's composed services, and the staging worker's own two calls claim and complete the bible job that route queued — the job's `lock_authority.approval_event_id` is that route's approval); T029 (`test_pipeline_world.py::test_every_job_spec_has_exactly_one_handler`: the handler registry covers every frozen job type exactly, with only `plan_episode` and `season_critic` still handlerless — **P2 + P5, green**); `test_story_v3_bible.py::test_the_bible_job_becomes_claimable_once_its_handler_is_registered` (**P2**) and `test_story_v3_promote_profile.py::test_the_profile_job_is_served_by_the_composed_lane` (**P5**): a handler-less runtime declares no V3 type and skips the queued job untouched; the composed one declares the type, claims it and completes it; `test_b3_end_to_end.py::test_the_composed_worker_completes_the_bible_and_queues_episode_one` (**P6**) |
| L2 | the lane gateway settles EVERY call kind; a proposal output never answers a bible call | `test_v3_bible_prompts.py::test_the_lane_output_dispatch_answers_each_call_kind`, `::test_the_composed_story_gateway_dispatches_by_call_kind`, `::test_an_echoed_marker_never_changes_the_dispatch` (**P1, green**); an UNSCRIPTED call completes on the composed gateway for the bible kind (`test_story_v3_bible.py::test_the_bible_job_becomes_claimable_once_its_handler_is_registered`, **P2**) and for the profile kind (`test_story_v3_promote_profile.py::test_the_profile_job_is_served_by_the_composed_lane`, **P5** — the answer is a PROFILE output: the job could not have succeeded on a bible or a proposal output); `test_b3_end_to_end.py::test_the_composed_worker_completes_the_bible_and_queues_episode_one` (**P6**, nothing scripted: the scope's call kinds are exactly `story-v3-propose`, `story-v3-bible` and `story-v3-bible-critic`, and every record on the gateway is re-derived as the lane's own mock over that record's persisted frozen request — `_assert_unscripted`); the profile kind the same way in each tier case (`::test_b_t4_appears_in_two_episodes_promotes`, …) |
| L3 | idempotent under resubmission | registration twice: `test_v3_bible_prompts.py::test_b3_prompts_register_idempotently_under_owner_package_b3` (**P1**); ONE replacement per failed job — the generation round advances once: `test_story_v3_bible.py::test_a_repeated_retry_creates_one_replacement` (**P2**) and `test_story_v3_promote_profile.py::test_a_repeated_retry_creates_one_replacement` (**P5**); a recovered completion writes exactly once: `test_story_v3_bible.py::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once` (one bible version, one seam version, one `job.succeeded`, one `LOCKED → BIBLE` advance, one `plan_episode(1)`; **P2/P3**) and `test_story_v3_promote_profile.py::test_death_at_the_profile_commit_boundary_replays_the_settled_output_exactly_once` (one `CharacterProfile`, one `job.succeeded`; **P5**) |
| L4 | both types bound in both compositions; the real `retry_failed` yields fresh call ids | bible: `test_story_v3_bible.py::test_the_operators_retry_routes_through_the_bible_replacement_with_fresh_call_ids`, `::test_both_compositions_bind_the_bible_replacement` (**P2**); profile: `test_story_v3_promote_profile.py::test_the_operators_retry_routes_through_the_profile_replacement_with_fresh_call_ids`, `::test_both_compositions_bind_the_profile_replacement` (**P5**). Each: the replacement's semantic key at `generation_round=2`, the unchanged `logical_work_id`, `replaces_job_id`, the preserved `causation_id`, the same pins; the failed generation's calls never re-accepted; the API composition's own `JobService` routes through it (no `retry:` key); end to end: `test_b3_end_to_end.py::test_a_failed_bible_job_retried_through_retry_failed_completes` (**P6**: the composed `JobService`'s own `retry_failed` on a job that blocked through the composed worker — the replacement at `generation_round=2`, `replaces_job_id` set, completes unscripted and clears the `BLOCKED (failed)` wait) |
| L5 | the completions call the shipped `finish_in`; the seam code is not edited | `test_story_v3_bible.py::test_the_bible_completion_refuses_a_worker_that_lost_its_name_lock` (**P2**, re-pinned to the two-call flow in P3) and `test_story_v3_promote_profile.py::test_the_profile_completion_refuses_a_worker_that_lost_its_name_lock` (**P5**): `WorkerOwnershipLost` propagates, the refusal's traceback runs through `finish_in` and through no earlier guarded mutation (`lease_guard`), the job stays RUNNING, no `job.succeeded`, nothing written. `S/core/jobs.py` and `S/workers/runtime.py` carry no diff in any B3 commit |
| L6 | the fence refuses a stale result; the composed step fences a repair attempt | bible: `test_story_v3_bible.py::test_a_stale_bible_result_is_never_written_as_current`, `::test_the_composed_story_step_fences_a_bible_repair_attempt_on_stale_content` (**P2/P3**); profile: `test_story_v3_promote_profile.py::test_a_stale_profile_result_is_never_written_as_current`, `::test_the_composed_story_step_fences_a_profile_repair_attempt_on_stale_content` (**P5**). Each: CANCELLED `STALE_CONTENT`, nothing written, and on the composed step only attempt 1 was frozen |
| L7 | each call resolves its pinned version; a mismatch is `Conflict`; a missing pin is refused; every frozen call passes the oracle | the oracle's base: `test_v3_bible_prompts.py::test_each_render_reproduces_the_registered_prompt_byte_for_byte[bible\|critic\|profile]`, `::test_the_pin_resolvers_answer_the_registered_version_or_nothing` (**P1**); bible: `test_story_v3_bible.py::test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin` (BOTH calls at the job's own later pinned versions; a tampered hash on EITHER pin → `CONFLICT`), `::test_a_bible_job_without_a_prompt_pin_is_refused_before_any_model_call[prompt_ref\|critic_prompt_ref]`, `::test_the_frozen_bible_prompt_is_the_pinned_render_over_the_real_inputs` (**P2 + P3**); profile: `test_story_v3_promote_profile.py::test_a_tampered_pin_is_refused_before_any_model_call`, `::test_a_profile_job_without_a_pin_is_refused_before_any_model_call`, `::test_the_profile_call_renders_its_own_pinned_version` (**P5**); the autouse OB-3 oracle (`b3_support.assert_every_story_v3_frozen_call_passes_ob3`) runs over EVERY frozen call of all three kinds in all three handler test files |
| L8 | every critic input is the real record; nothing renders as an empty block | `test_v3_bible_prompts.py::test_untrusted_input_reaches_the_model_verbatim_inside_its_block[bible\|critic\|profile]`, `::test_the_joey_digest_is_embedded_byte_identical_and_credited` (**P1**); the approved proposal resolved by LOCK hash, never guessed: `test_story_v3_bible.py::test_a_lock_authority_that_does_not_resolve_is_refused_before_any_model_call[proposal_hash\|approval_event]` (**P2**); the deterministic critic over real sealed records: `test_v3_bible_critic.py` (66 cases) (**P3**); the critic prompt over the stored candidate and the approved proposal: `test_story_v3_bible.py::test_the_frozen_critic_prompt_carries_the_candidate_bible_and_the_approved_proposal` (**P3**); the profile prompt over the role's REAL lines and scenes and the current bible: `test_story_v3_promote_profile.py::test_the_profile_prompt_carries_the_roles_real_lines_and_scenes_and_the_bible`, and the key that is not an extras role refused: `::test_a_key_that_is_not_an_extras_role_of_the_current_bible_is_refused[lead\|nobody]` (**P5**) |
| L9 | one-pass substitution | `test_v3_bible_prompts.py::test_render_never_rewrites_markers_inside_inserted_text` (**P1**); the same invariant on the repair prompt: `test_story_v3_bible.py::test_a_critics_forged_evidence_stays_on_value_lines_in_the_repair_prompt` (**P3**) |
| L10 | the crash test drives the real handler until the model results are settled, dies at the boundary, and recovery replays with no model call | bible, generation AND critic calls settled: `test_story_v3_bible.py::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once` (**P2/P3**); profile, its twin: `test_story_v3_promote_profile.py::test_death_at_the_profile_commit_boundary_replays_the_settled_output_exactly_once` (**P5**). Each: both/the operation(s) `SUCCEEDED` and the stored output equal to the script BEFORE the fault; the job RUNNING and nothing written; recovery by lease expiry → `requeue_expired` → a fresh claim with an EMPTY-script gateway (`healthy_client.calls == []`) |
| L11 | **does not apply** — B3 adds no route; B2's `v3_api.py:239` site is a card, not fixed here | — |

## Hand-off seam points

(`file:line` at the P5 commit `1b1ba86` — P6 changes no source file; re-read in session 4)

| For | Where | What |
|---|---|---|
| B4 | `S/story_v3/bible.py:662` `_enqueue_episode_one`, called from `complete_bible` (`:707`) at `:813-820` (**landed, P2**; lines at P5) | B3 enqueues `story_v3.plan_episode(1)` UNPINNED; B4 adds its prompt pins to `PlanEpisodeStepInput` and stamps them at this site |
| B4 | `S/story_v3/demands.py:24-59` (**landed, P2**) | the demand logical-key derivations (`character_`, `extras_role_`, `location_`, `prop_`, `outfit_`, `appearance_state_`, `voice_demand_key`, `demand_id`) — B4's pack minting must call the same functions, or a seed's id and a pack's id for one outfit differ |
| B4 | `S/story_v3/bible.py:210` `load_bible_job_inputs` (`:161` `approved_proposal`, `:190` `require_lock_approval`) (**landed, P2**) | how the approved proposal is resolved by LOCK hash and the approval event confirmed — the reader B4's planner reuses |
| B4 + B5 | `S/story_v3/bible.py:507` `_judged` (the two critics, in order) and `S/story_v3/bible_critic.py:479` `critique_bible` (**landed, P3**) | a bible job of ANY round runs both critics through these two functions unchanged — B5's round *k+1* regeneration needs no critic code of its own |
| B5 | **`S/story_v3/promote_profile.py:394` `complete_promoted_profile` — the finalization point is `:456`** (**landed, P5**) | "The last `promote_profile` runs finalization inline" (phase-B §7.1): B5's join goes at `:456` — after the read-back (`:454-455`) and before the fault hook (`:459`) and the return — on the held #2a row. Nothing else changes in the function: no #4, no advance, no continuation |
| B5 | **the promotion enqueue — B5 writes it**; its reference shape is the test builder `X/integration/v3/b3_support.py:936` `enqueue_profile` (**P5**; the e2e tier cases enqueue through it, **P6**) | ONE `story_v3.promote_profile` job per `PromotionPlanEntry`: `track="planning"`, `expected_content_revision` = the scope's current one, `round` = the entry's `bible_round`, `generation_round` = the scope's current generation round, the scope's REAL intake ref, `character_key` = the entry's key, `prompt_ref=prompts_b3.promoted_profile_prompt_ref(tx)`; `logical_work_id=story_v3_logical_work_id("profile", scope, character_key=key)` — **`character_key` is keyword-only** (two positional calls failed in this build); the semantic key `story_v3_semantic_key("story_v3.promote_profile", scope, round=…, generation_round=…, character_key=key)` |
| B5 | `S/story_v3/prompts_b3.py:1082` — `promoted_profile_prompt_ref(tx)` (**landed, P1**) | the pin resolver B5's promotion enqueue calls — B5 cannot ship an unpinned profile job (the handler refuses one before any model call) |
| B5 | `S/story_v3/promote_profile.py:118` `load_profile_job_inputs` (**landed, P5**) | how the handler finds the scope's current packs (`episode:<scope>:<n>` for n = 1, 2, … until the store answers `None`) and derives `speaks` — B5's post-promotion re-validation (PB-13) reads the same packs |
| B5 | `S/story_v3/prompts_b3.py:1072-1077` — `bible_prompt_ref`, `bible_critic_prompt_ref` (**landed, P1**) | the resolvers B2's LOCK Approve already calls (`lock_gate.py:212-213`); B5's `round > 1` bible enqueue calls the same two |
| B5 | `S/story_v3/bible.py:812` — `complete_bible`'s `payload.round == 1` branch (**landed, P2**) | the `round > 1` bible continuation (a `BIBLE_SECTION` Revise's scoped regeneration) is B5's; today such a completion writes both documents, finishes the job and enqueues nothing |
| B5 | `S/story_v3/bible.py:833` `enqueue_bible_replacement`, `:904` `bind_bible_replacement`; `S/story_v3/promote_profile.py:467` `enqueue_profile_replacement`, `:545` `bind_profile_replacement` (**landed, P2/P5**) | the replacement shape any later `story_v3.*` type's PB-2 retry mirrors |
| B5 | `S/story_v3/bible_critic.py:156` `finding_summary` — the shape of `Succeeded.result["findings"]` (**landed, P3**) | the job result B5 reads to find the round that wrote the current bible (`version`) carries `attempts` and `findings` beside it; an LLM finding's rule id is namespaced `llm:` |
| B5 | `S/story_v3/tiers.py:127` `initial_tier_table`, `:159` `count_appearances`, `:188` `meets_triggers`, `:203` `build_promotion_plan`, `:248` `effective_tier_table`, `:264` `read_promoted_profiles` (**landed, P4**; lines at P5) | the promotion caller: B5 reads the scope's current packs and the already-promoted keys, builds the plan and enqueues one job per entry; `apply_tier_update` is B5's code, living beside these |
| B4, B5 | A1's `track_waits` view (`microdrama/migrations/0031_v3_job_workscope.sql:130-143`) and `X/integration/v3/b3_support.py:238` `planning_waits` (**P6**) | **every enqueue must carry a `logical_work_id`.** The view projects `BLOCKED (failed)` (`BLOCKED_FAILED` / `failed_terminal`) only for a FAILED job that has one; a validated replacement's success clears it. B3's enqueues do (`bible.py:702` for the continuation; the replacement factories keep the failed job's). B4's episode jobs and B5's season-critic and promotion jobs must too — or a failure there shows no wait and the scope reads as idle. Tests read the projection through `planning_waits` / `BLOCKED_FAILED` |

## Deviations

Recorded, none of them a change to what the brief asked B3 to prove:

1. **The sweep ran as more batches than the brief's "split by directory"** — its own "split by file if one
   directory still exceeds [10 minutes]". Under a 45 % CPU quota on a host at load 19–27: `tests/unit/editing`
   in five batches (its four long `test_hooks_candidates.py` cases take ~110 s each), `core`, `publishing`,
   `qa`, `registry`, `rendering` and `review` in two to four each; `tests/integration/v3` in six alphabetical,
   contiguous batches; `tests/integration/pipeline` in three. Every test ran exactly once on the final tree
   ("Final sweep").
2. **The staging-app guard is stronger than asked.** The brief names "the staging app's V3 route set is
   exactly B2's"; the case pins the WHOLE route set (53 routes, 22 V3). A later package that adds a route must
   update `B2_HEAD_ROUTES` deliberately.
3. **P6 touches four cases of P2/P3/P5's test files** — one appended line each (the `BLOCKED (failed)`
   projection their docstrings already claimed) — and adds the staging-app route case beyond the brief's named
   cases. Both are B3's own files; nothing is weakened.
4. **WIP branch names.** The brief's pattern is `wip/b3-p<N>-red`; session 3 recorded P6's first red on
   `wip/b3-p6-tests` (`9efb98a`); the final red is on `wip/b3-p6-red-final` (`28fa36c` → `28a7f3d`), as
   P2–P5's were.
5. **Tooling inside the brief's rules, recorded because it shaped the sweep.** The runner bounds each batch with
   `timeout -s INT -k 60`, so an overrun lets pytest's teardown stop the ephemeral database and leaves no stray
   scope unit. The first sweep script refused to start a batch while the previous batch's scope was still
   winding down — chain A stopped after `s-u11a` for that reason (eight batches green) and was resumed; the
   script now excludes only the previous batch's own unit.

## Findings

(recorded, not fixed — for the orchestrator's cards)

1. **The stale-cancelled bible job has no Retry path** (the brief's own finding). A bible job CANCELLED
   for stale content (not FAILED) leaves the scope at `LOCKED` with no Retry path — `retry_failed`
   requires `FAILED`. The same class as B2's report finding 7. P2's
   `test_a_stale_bible_result_is_never_written_as_current` shows the state the scope is left in.
   *(P6, verified against the view: it projects NO `track_waits` row either — the view has a `FAILED`
   branch and none for a `CANCELLED` job — so the scope reads as idle.)*
2. **A bible job with a missing or TAMPERED pin can never succeed, and Retry repeats the failure**
   (note §17 finding 3, extended in P2). The handler refuses `SCHEMA_INVALID` / `CONFLICT` before any
   model call; the replacement factory copies the pins unchanged. Unreachable from B3's own enqueue
   (B2's Approve pins both); reachable only from a pre-B3 deployment or a hand-edited job input. A
   retry that re-resolves the pins at their registered versions would be new behaviour.
3. **B2's open `handlers.py` admission finding applies to B3's handler too** (note §17 finding 2): the
   shared lane's admission seam runs before a terminal replay as well, so a content revision that
   moves while a REPAIR attempt's call is in flight can leave that call unsettled on the next claim.
   B3's L6 test covers the window before a second call exists. The fix belongs to the shared lane
   (B4 P0.5).
4. **The compound demand logical-key formats are pinned only by B1's example values** (note §17
   finding 4). `demands.py` is now the one minter; B4's and B5's briefs should name it.
5. **A test-ordering trap for later briefs**: with the fake clock, jobs enqueued without a clock
   advance share `created_at`; any helper that orders jobs by `(created_at, id)` is random. B3's
   `b3_support.jobs_in_enqueue_order` orders by the append position of the job's first domain event.
6. **The bible critic's MAJOR and MINOR evidence is not kept** (P3). The note's pinned shape — the
   job's `Succeeded.result` carries `[{"rule_id", "severity", "source"}]` — keeps only the rule id
   and the severity of a non-blocking LLM finding; its `target` and `evidence` live in the repair
   prompt of an attempt that needed one and nowhere else once the job succeeds. B5's season critic
   reviews the whole season again at STORY LOCK, so nothing blocks on it — but if the Bible tab (B6)
   or the operator should SEE what the bible critic flagged, that needs a place to persist it (the
   brief's fact 4: no bible critic document can be persisted today — a B1 contract change, a ruling)
   or a wider result shape. Recorded, not built.

7. **The bible's declared `extras_roles[].framing` plays no part in promotion** (P4). The triggers
   read only the PACKS' framings and lines (phase-B §4.2; C-M13a). A role the bible declares
   `RECOGNISABLE` stays `EXTRA` until the packs give it a line, a second episode or a second
   recognisable scene. As specified — recorded so B6's tabs never present the declared framing as
   a tier, and so nobody "fixes" `tiers.py` to read it.
8. **A `BACKGROUND` appearance in two episodes promotes** (P4 — a reading for the orchestrator to
   confirm). "Appears" is C-M13a's: at least one line or one visible-cast entry, whatever the
   framing. So `BACKGROUND` in five scenes of ONE episode stays `EXTRA` (the brief's clause), but
   the same role `BACKGROUND` in two episodes meets `TWO_EPISODES`. `test_v3_tiers.py::
   test_background_in_five_scenes_stays_extra` pins both halves. If the operator wants
   background-only appearances never to promote, that is a spec change, not a build fix.
9. **A FAILED job projects `BLOCKED (failed)` only if it carries a `logical_work_id`** (P6). A1's
   `track_waits` view keys the wait on it. Every B3 enqueue carries one; recorded for B4's and B5's briefs
   ("Hand-off seam points").
10. **Four `test_hooks_candidates.py` cases take ~110 s each under a 45 % CPU quota** (P6, the sweep) — they
    assemble ~32 s of real footage through ffmpeg, four times over. This is the main reason "a whole directory
    can run ~an hour" in `tests/unit/editing`; the chain's verify runs without the quota. A note for whoever
    plans batches, not a defect.

## Pending-ruling items

- **The Joey digest's rights reading** (expected). Master `SPEC-v3.md` §12.1: "Joey's skills: internal
  method only, credited, not redistributed, **full text never embedded**"; §18: "Internal method only;
  no redistribution or embedding". Phase-B §4.1: the bible call is "given the LOCK authority, the
  approved proposal and the Joey method digest (`joey-digest.md`; internal method only, no
  redistribution)". **B3's reading:** the two are consistent if "full text" means the skills' own files
  and the *digest* is a derived summary — phase-B v0.7 (accepted 22 Nov) is the later, more specific
  instruction and DECISIONS (24 Nov 16:58Z) already lists this as "open for the operator before any
  LIVE run". B3 follows phase-B §4.1 and the brief's default: the digest is embedded byte-identical in
  the registered bible prompt, credited in a fixed line, never persisted in any story record and never
  exported. **Offline/mock builds are unaffected; no live call has been made.** Three facts the
  operator should weigh: (a) the digest is an AI-written 30,140-byte summary that quotes and
  paraphrases the skills extensively, not a thin index; (b) it carries machine-local absolute paths
  (`/tmp/claude-0/…`, `/root/.claude/skills/…`) and conversational lines ("No files were changed"),
  which will reach a live model verbatim; (c) its own last section records that no explicit licence
  exists in the source files — "Made by Joey" is attribution, not a licence. Embedding it in a live
  prompt sends it to the model provider.

## Final sweep (once, at the end — 25 Nov 2026, sessions 3 and 4; the tree P6 commits)

The brief's order, in batches under 10 minutes each (`systemd-run --scope -p CPUQuota=45%`, the offline env,
each batch its own log and one-line summary in `/tmp/claude-0/b3-work/<batch>.{log,summary}`; host load
average 19–27 throughout). **Every test passed; none is skipped, xfailed or outstanding.**

| Suite | Batches (passed) | Total |
|---|---|---|
| `tests/unit` | analytics + api + contracts + scaffold `s-u1` (152) · budget `s-u2` (237) · community + references + research + story `s-u3` (256) · core `s-u4a` + `s-u4b` (176 + 289) · pipeline + workers `s-u5` (182) · llm `s-u6` (123) · editing `s-u7a` + `s-u7c` + `s-u7b2` + `s-u7b1` + `s-u7b3` (49 + 36 + 10 + 8 + 3 = 106) · memberships `s-u8` (69) · publishing `s-u9a` + `s-u9b` (175 + 96) · qa `s-u10a` + `s-u10b` (95 + 91) · registry `s-u11a` + `s-u11b` (159 + 153) · rendering `s-r1`…`s-r4` (150 + 110 + 149 + 153) · review `s-rv1`…`s-rv3` (101 + 132 + 136) · testing_harness + `test_lock_tracer.py` `s-h1` (170) | **3,460** |
| `tests/integration/pipeline` | `s-i1` (6) + `s-i1b` (1) + `s-i2` (46) | **53** |
| `tests/integration/v3` | `s-i4a` (145) + `s-i4b` (238) + `s-i4c` (177) + `s-i4d` (113) + `s-i4e` (56) + `s-i4f` (150) | **879** |
| `tests/contract` | `s-c1` (166) + `s-c2` (152) + `s-c3` (188) | **506** |

**Total: 4,898 passed, 0 failed, 0 errors.** B3's own additions over the base: +1 in `tests/unit` (the staging
route guard) and +171 in `tests/integration/v3` (168 in the six new files — 11 + 27 + 25 + 66 + 19 + 20; +4
appended to `test_lock_order.py`; −1: the `LOCKED → BIBLE` A1V10 parametrization that shipped with OB-7).

How the batches were cut, so the counts can be re-derived:

- **Three batches overran the 10-minute bound** under the host's load — `s-u7b` (17 of 21 editing cases),
  `s-u7b1` (8 of 11), `s-i1` (6 of 7 pipeline cases). In each the runner's own bound stopped pytest cleanly
  (`timeout -s INT -k 60`: pytest's teardown stopped the ephemeral database; no stray unit was left — checked
  with `systemctl list-units 'b3-*'` before every following batch), and the tests it had not reached were re-run
  in smaller batches and passed: by file (`s-u7b2`, the 10 `test_editing_service.py` cases) and by node id
  (`s-u7b3`: three `test_hooks_candidates.py` cases, 38 s / 17 s / 2 s under the quota; `s-i1b`:
  `test_scheduler_and_workers_drive_release_with_only_the_two_gates`, 264 s). The four long
  `test_hooks_candidates.py` cases take ~110 s each under the quota — the reason that file cannot share a
  batch with its neighbours here.
- **Every file ran on its final bytes.** Session 4 edited five test files after session 3's unit batches: the
  serve file was final before `s-u1` ran; the two handler files ran in `s-i4d` after the edits; the e2e file
  ran in `s-i4a` with 10 of its 11 cases, then complete in `p6-green-final` (63 passed with the two handler
  files).
- `make lint` — "All checks passed!" / "767 files already formatted"; `make contracts-check` — "contracts
  2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK". Migration tail — `0080`–`0083`, nothing after.

**Extra, beyond the brief's list (session 4; the same runner, alphabetical and contiguous): the five other
`tests/integration/*` directories — 336 passed, 0 failed.** `llm_gateway` 88 (`s-x-lg1` 39 + `s-x-lg2` 49) ·
`persistence` 167 (`s-x-p1` 101 + `s-x-p2` 66) · `scaffold` + `script_maker` 11 (`s-x-ss`) · `validation` 70
(`s-x-v1` 30; `s-x-v2` 28 before its bound, then `s-x-v2a` 1 + `s-x-v2b` 6 + `s-x-v2c` 5 — its
`test_owner_metadata_survives_…` and `test_intake_born_season_reaches_…` take 270 s and 250 s each under the
quota). Neither the brief's sweep nor the chain's verify names them (`chains/b3.toml` runs `tests/unit`,
`tests/integration/pipeline` and `tests/integration/v3 tests/contract` — not `make check`, which would include
them), and B3 edits the composition they import (`handlers.py`, `world.py`, `compose.py`, `mocks.py`), so they
were run for insurance. **Everything run on the P6 tree: 5,234 passed, 0 failed.**

Not run here, per the brief (the chain's verify runs the last two): `make check` as one command, `make pilot`,
`make v3-pilot`.

## Test invocation

```
# one batch: its own log and a one-line summary (rc, seconds, pytest's last line)
/tmp/claude-0/b3-work/run2.sh <name> <pytest targets in the suite's alphabetical order>

# what the runner does:
cd /root/AIVORA/drama-box/.scratch/b3-bible/microdrama
env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false \
    MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false \
    PATH="/usr/sbin:$PATH" \
    systemd-run --scope -p CPUQuota=45% --quiet --unit=b3-<name> \
    timeout -s INT -k 60 ${B3_LIMIT:-560} .venv/bin/python -m pytest <targets> -p no:cacheprovider \
        --basetemp=/tmp/claude-0/b3-basetemp/<name> -q --tb=short > /tmp/claude-0/b3-work/<name>.log 2>&1

# a sweep chain: batches in order, one spec line each ("<name>|<pytest args>")
/tmp/claude-0/b3-work/sweep3.sh <chain> <spec-file>
```

## Fix round (25 Nov 2026) — the four BLOCKING findings of the Codex review at `888e25c`

Exactly one round, exactly the four findings. One test per finding — finding 3 has two layers (the critic
and the pure tier functions), one test each — every test ADDED to a suite the build already used; no test
file rewritten, no existing test changed. No migration, no contract edit (`make contracts-check` — "contracts
2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK"), no `LOCK-ORDER.md` edit, no V1/V2
contract-module edit, no edit to `S/core/jobs.py` or `S/workers/runtime.py`, no new finding opened (one
recorded, below). Pins: `B3-design-note.md` v0.7 (§18 item 22). Commit `46637e0` — tests and fixes in one
commit, on top of `888e25c`; the branch was not rebased, merged or moved.

### Finding → change → test

| # | Site at `888e25c` | The change | Test (`X/` = `microdrama/tests/`) |
|---|-------------------|------------|----------------------------------|
| 1 | `S/story_v3/lock_gate.py:212` | `S/pipeline/production.py::build_production_world` — the composition behind `serve --production`, which registers the SAME LOCK handler — now calls `register_b3_prompts(db)` after its qualification gate and before it returns the world: the registry holds the three B3 prompts before any Approve can run through it, and a refused world writes nothing. The callback is not edited: a composition that never registered still fails loudly (`NotFound`, nothing committed) — the defect was the third composition that ships the handler without the rows its Approve reads. | `X/integration/v3/test_b3_end_to_end.py::test_the_production_apps_lock_approve_pins_bible_prompts_registered_at_its_build` |
| 2 | `S/pipeline/handlers.py:681` | The lane's request-reconstructing gateway has ONE builder, `handlers.build_story_gateway(db)` (`AutoSettlingFakeGateway(output_for=mock_story_output, request_for=frozen_request_text)`); the story step is built over it, and so is the composed reconciler (`world._build_llm_reconciler`, which built a bare `FakeLlmGatewayClient()`). Both now answer for a call from the same persisted frozen request. | `X/integration/v3/test_b3_end_to_end.py::test_death_after_submit_before_parking_recovers_through_the_composed_reconciler` |
| 3 | `S/story_v3/tiers.py:222` | (a) `S/story_v3/bible_critic.py`: a fourteenth deterministic rule, `BIBLE_CAST_KEY_COLLISION` (CRITICAL; one finding per LATER declaration, in document order) — two extras roles, two characters, or an extras role under a character's key; emitted between the tier rule and the ledger family. (b) `S/story_v3/tiers.py`: `initial_tier_table` keeps each cast key ONCE (a character's declaration wins over a same-keyed extras role's), and `effective_tier_table` reads a standalone profile for an `EXTRAS_ROLE` entry only. | `X/integration/v3/test_v3_bible_critic.py::test_a_cast_key_declared_twice_is_critical_in_each_shape`; `X/integration/v3/test_v3_tiers.py::test_a_cast_key_declared_twice_plans_one_entry_and_never_re_tiers_a_character` |
| 4 | `S/story_v3/bible.py:799` | `advanced = payload.round == 1 and track["planning_state"] == "LOCKED"` — the round is a condition of its own; a later round's completion changes nothing whatever the track reads. The lock chain is unchanged (a later round still takes #2a, the fence and #4). | `X/integration/v3/test_story_v3_bible.py::test_a_later_bible_round_on_a_still_locked_track_advances_nothing` |

### Red lines

All five **FAILED on a pristine export of `888e25c`** with the FINAL four test files copied over it
(`git archive 888e25c microdrama/{src,migrations,contracts,deployment,evidence,tests} microdrama/pyproject.toml`
into `/tmp/claude-0/b3-fix1/head/`, run from the export's own directory) — `5 failed in 19.71s`, each on
its finding's assertion:

- 1 — the production app's decision route answered `404 {"code":"NOT_FOUND","message":"no registered prompt
  at the pinned version","details":{"prompt_id":"story_v3.bible","version":1}}`.
- 2 — `[('SUBMITTED', None, 'VANISHED_UNKNOWN')] != [('SUBMITTED', 'DONE', 'DONE_SETTLED')]`.
- 3 (the critic) — `[] != [('BIBLE_CAST_KEY_COLLISION', 'extras_roles[1].role_key'), …]`.
- 3 (the tiers) — the table carried two extra entries (`market-crowd` twice, and `lead` as an `EXTRAS_ROLE`).
- 4 — `(True, None) != (False, None)`.

How the unseeded registry of finding 1's test is built: `v3_llm_prompts` is **append-only** (the store
rejects a DELETE), so the staging world is built under a `MonkeyPatch.context()` that turns its one
`register_b3_prompts` call into a no-op, the intake and the proposal run through the real surfaces, and the
patch is gone before the production world is built. Two corrections to that test's first draft, both made
BEFORE the red above was recorded: it signed in a second owner (a season is its owner's — the route answers
another owner `404 … season … not found`, which is owner scoping, not the registry), and it spoke http to the
production app (which sets Secure cookies, being served over TLS; the client now uses
`base_url="https://testserver"`).

### Green lines

The five on the working tree. The tests of the files changed, while fixing (alphabetical, under the 45 %
quota, host load 23–29): `test_b3_end_to_end.py` + `test_b2_end_to_end.py` + `test_production_composition.py`
+ `test_scheduler_recovery.py` — 77 passed; `test_story_v3_bible.py` + `test_story_v3_promote_profile.py` +
`test_story_v3_propose.py` — 80 passed; `test_lock_order.py` + `test_v3_bible_critic.py` +
`test_v3_bible_prompts.py` + `test_v3_lock_decisions.py` + `test_v3_tiers.py` — 156 passed;
`X/unit/api/test_serve_entries.py` + `X/unit/llm/` (three files) + `X/unit/pipeline` +
`X/unit/publishing/test_w09_discovery.py` + `X/unit/review/test_v3_tab_vector.py` — 259 passed;
`test_scheduler_driven_path.py` + `test_v3_pilot.py` + `test_story_v3_claim_availability.py` +
`test_runtime_lanes.py` — 31 passed. After those runs only two docstrings were reworded (`handlers.py`,
`tiers.py`); every file ran on its final bytes in the sweep below.

### Mutation checks (finding 3's three guards)

Each guard reverted ALONE on a copy — the pristine export with the fixed `src` overlaid and one string
replaced (`/tmp/claude-0/b3-fix1/mut/`); the worktree untouched. Without the role-kind guard →
`('lead', 'SUPPORTING', 'profile') != ('lead', 'PRINCIPAL', 'bible')`; without the table's de-duplication →
the two extra entries; without the critic rule → `[]`. Each of the two tests needs each of its guards.

### The sweep (once, at the end — the fix-round tree)

The brief's order, the build's batches (`/tmp/claude-0/b3-fix1/sweep/`: `run.sh`, `sweep.sh`, the three spec
files; each batch its own log and one-line summary). **51 batches, every one rc=0: 5,240 passed, 0 failed,
0 errors; none skipped, xfailed or outstanding.**

| Suite | Batches (passed) | Total |
|---|---|---|
| `tests/unit` | `u1` (152) · `u2` (237) · `u3` (256) · `u4a` + `u4b` (176 + 289) · `u5` (182) · `u6` (123) · editing `u7a` + `u7b2` + `u7b1x` + `u7b1y` + `u7b3` + `u7c` (49 + 10 + 6 + 2 + 3 + 36 = 106) · `u8` (69) · `u9a` + `u9b` (175 + 96) · `u10a` + `u10b` (95 + 91) · `u11a` + `u11b` (159 + 153) · `r1`…`r4` (150 + 110 + 149 + 153) · `rv1`…`rv3` (101 + 132 + 136) · `h1` (170) | **3,460** |
| `tests/integration/pipeline` | `i1a` (1) + `i1b` (4) + `i1c` (2) + `i2` (46) | **53** |
| `tests/integration/v3` | `i4a` (148) + `i4b` (238) + `i4c` (177) + `i4d` (114) + `i4e` (56) + `i4f` (152) | **885** |
| `tests/contract` | `c1` (166) + `c2` (152) + `c3` (188) | **506** |
| the other `tests/integration/*` (beyond the brief's list, run for the same insurance as the build's: this round edits `handlers.py`, `world.py` and `production.py` again) | `llm_gateway` 88 (39 + 49) · `persistence` 167 (101 + 66) · `scaffold` + `script_maker` 11 · `validation` 70 (30 + 28 + 1 + 6 + 5) | **336** |

5,240 = the base's 5,235 + this round's five. (The build's sweep reported 5,234 because its `s-i4a` held ten
of the end-to-end file's eleven cases, the eleventh passing in a separate run.) Three batches that overran
the build's 10-minute bound were cut smaller here — `test_hooks_candidates.py` by node id (its four ~110 s
cases in two batches), the three long `integration/pipeline` files one per batch, `validation`'s two slow
files by node id — and none overran. Two things a later session should know before reusing the build's spec
files: `spec-b.txt` / `spec-b2.txt` name `test_t031_r5b_timing.py` (the file is `test_t031_r5b_timings.py`),
so this round's specs were checked with a script that lists every test file on disk against the spec
targets — each exactly once, the two split files twice by node id.

`make lint` — "All checks passed!" / "767 files already formatted"; `make contracts-check` — "contracts
2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK". Migration tail — `0081`, `0082`, `0083`,
nothing after. Not run here, per the brief (the chain's verify runs them): `make check`, `make pilot`,
`make v3-pilot`.

### Design-note edits (v0.7) and shared-registry edits

Note §18 item 22: §2.6 (the production composition registers B3's prompts), §3.2 (the one gateway builder;
the reconciler shares it), §4.5 step 7 (the advance needs `round == 1` AND `LOCKED`), §5.2 (rule i), §7.1 and
§7.4 (each key once; a profile stands for an extras role only), §10 and §12 (the two composition rows).

Code, each strictly additive beside the fix itself:

- `S/pipeline/production.py` — one import and one call: `register_b3_prompts(db)` in
  `build_production_world`. (Not in the brief's shared-surface list and not in its expected-untouched list:
  the brief names two compositions, and this is the third that registers the LOCK handler.)
- `S/pipeline/handlers.py` — `build_story_gateway(db)`; the lane's gateway construction and its comment
  moved into it; three lazy imports of the story lane narrowed accordingly.
- `S/pipeline/world.py` — `_build_llm_reconciler` builds over `build_story_gateway(db)`; its docstring
  rewritten (it still said no `llm.subscription` operation exists in the offline world).
- `S/story_v3/bible_critic.py` — `RULE_CAST_KEY_COLLISION`, `_cast_key_findings`, wired after the tier rule;
  the module docstring's table and `__all__`.
- `S/story_v3/tiers.py` — `initial_tier_table` (each key once), `effective_tier_table` (the role-kind
  guard); the module and function docstrings.
- `S/story_v3/bible.py` — `complete_bible`: the advance condition and its comments.
- Tests: `X/integration/v3/test_b3_end_to_end.py` (+2 cases), `test_story_v3_bible.py` (+1),
  `test_v3_bible_critic.py` (+1), `test_v3_tiers.py` (+1).

### Recorded, not fixed (for the orchestrator's cards)

4. **The production composition registers no B2 prompt and binds no replacement factory.** By code reading
   at the fix-round tree, not reproduced: `register_b2_prompts` and B2/B3's three `bind_*_replacement` calls
   sit in `api/compose.py` and `pipeline/world.py` only; `build_production_world` calls neither.
   `SeasonConceptLockHandler._revise` resolves `story_v3.propose` from the registry (`_prompt_ref`), so a
   LOCK **Revise** through `serve --production` would raise the same `NotFound` as finding 1 on a database
   no staging composition has booted against; and the production app's Retry of a failed story job takes the
   generic re-enqueue (no bound factory there) — B2's Codex finding 3's class. Both B2's. Not reproduced
   because the registry is append-only (the state cannot be shaped from a database a staging world built; it
   needs the handler-free round seed of `test_v3_lock_decisions.py`).

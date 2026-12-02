# B2 design note: intake, `story_v3.propose`, the LOCK handler, and the D5 completion seam

**Version 0.1, 23 Nov 2026. Author: GLM (P0, written with the diff — before any code).**
**Version 0.2, 24 Nov 2026: §13 pins the fix round's twelve BLOCKING findings (review of
`5986b2e`), with inline markers at each superseded line.**
Base: `3a15518c4a1f799387f120d03fc45a8a922dd8c1` (`feat/microdrama-m0-m4` head with B1
fast-forwarded; worktree `.scratch/b2-intake`, branch `feat/b2-intake`). Not committed; the
build's authority — updated before every commit, each edit listed in the build report under
"Design-note edits".

Sources: phase-B-spec.md v0.7 (§2/§2.2/§2.4 D5/§3/§7/§9/§11 B2 row/§12 B-T3/§13/§20);
B1-design-note.md v0.4 (§2.2/§2.4/§2.5/§5 D5-D6/§6/§7/§8/§9); b1-build-REPORT.md (anchors,
shared-registry edits, the fix round's six findings — especially #1: the LOCK Approve target
validator sits on the **command model** and the LOCK gate is **SEASON_CONCEPT**);
phase-b-v07-REPORT.md "Build readiness" (1)/(3)/(4 B2 edge)/(5); LOCK-ORDER.md v1.4.1
(§2 ranks, §3 (v1.4, B) guard row, §7 tracer); DECISIONS §"Phase B" (OB-1/OB-6/OB-7/OB-14).

**B2 owns no migration.** The tail re-audit at base: `0080_v3_story_documents.sql`,
`0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`,
`0083_v3_episode_story_bindings.sql` — B1's four, nothing after. Everything B2 persists into
already exists (B1's four tables + A's). If a migration seems needed: stop, NEEDS RULING.

## 0. Step-0 anchor sweep (at `3a15518`)

Brief-time facts re-verified; every anchor below confirmed at base (grep + range read):

- `S/workers/runtime.py` — handler call **`:349`** (`outcome = handler(context)`), the ordinary
  `self._finish(job, outcome, now=now)` at **`:418`**; the `Deferred` branch `:406-417`;
  `WorkerRuntime.__init__` freezes `frozenset(deployment.handlers)` (`:208` area, B1-11);
  `WorkerDeployment.v3_job_types :145`; `_finish :507`; `RunReport.action` docstring
  `:171-175`. The B1 fix round moved nothing here.
- `S/core/jobs.py` — `_lock :409`, `_holds_lease :1043`, `finish :1087`, `_apply_finish :1121`,
  `finish_with_operation :1154`, `enqueue :463` (semantic-key/`IdempotencyConflict` check
  `:527-536`, tracked-job rules `:548-642`, fence call `:633-642`), `claim :834` with
  `handler_job_types` at `:841` (filter `:882/:888`); outcome dataclasses `:71-114`;
  `JobOutcome :114`; `_finish_plan :306` (unknown outcome → `SchemaInvalid`); `_move :430`
  (clears the lease, bumps revision, emits `job.<status>`); `context :1862`.
- `S/core/v3_tracks.py` — `AVAILABLE_PLANNING_EDGES :84` exact, still `{}`; gate map
  `PLANNING_GATE_EDGES :86-90` (`"LOCKED": SEASON_CONCEPT`); `_GATE_EDGE_SOURCES :92`
  (`"LOCKED": "PROPOSED"`); `open_gate :570` (locks the track FOR UPDATE, idempotent on an
  already-open activation, emits `gate.opened`); `advance_planning :754` (gate edges prove
  their DECIDED event via `v3_require_gate_approval :644`; plain edges consult
  `AVAILABLE_PLANNING_EDGES :789`; `expected_revision` gate `:802`); `fence :288`;
  `FenceScope :182`; `create_v3_season :1024` with the inner `action` at **`:1048-1084`**
  (brief said `:1047`; the `def action` line is `:1048` — recorded as drift);
  `advance_planning_for_decision :852` (writes the planning STATE only; no revision bump).
- `S/core/v3_gates.py` — `GateBinding :47`; `resolve_binding :81` (ancestry → exact open
  activation → handler-recomputed binding → authoritative revisions from the locked track);
  `GateHandler` protocol `:154-181` (`binding`/`conditions`/`on_decision`);
  `GateHandlerRegistry :184`; `lock_scope_track :242`; `finalize_scope_revision :279`
  (`LOCK_FENCE_GATES = (STORY_LOCK, CAST_LOCK) :232` — **SEASON_CONCEPT is NOT a fence gate**:
  a LOCK Approve bumps `revision` only, never `content_revision`);
  `V3DecisionService.decide :364` (idempotency + preflight + `_decide_action :388`: ownership
  probe → `lock_scope_track` → seasons FOR UPDATE → `require_workflow` → `resolve_binding` →
  three-way comparison `:436-459` → `conditions :462` → `record_v3_decision :468` →
  `on_decision :479` → `finalize_scope_revision :492`); the missing-handler `NOT_AVAILABLE`
  branch at `:383-385`; `build_v3_decision_service :747` (zero production handlers).
- `S/contracts/v3.py` — `RevisionTargetKind :31` (five B kinds at `:40-44`);
  `V3DecisionCommand :58` with `target :78` and `_decision_rules :81-124`: SEASON_CONCEPT +
  APPROVE **requires** `{kind: PROPOSAL, id}`, every other combination refuses a non-null
  target (the B1 fix round's finding #1); season-gate REVISE ⇔ non-empty notes `:118`;
  `V3ScopedStepInput :181`.
- `S/contracts/v3_story.py` — `ConceptIntakeV3 :222` (`IntakeMode = Literal["TITLE"] :219`);
  `SeasonProposalV3 :247` (all master §4.1 fields incl. `originality_notes`/`rights_notes`);
  `ProposalRoundV3 :275` (`round`, `generation_round`, intake triple, 2–3 proposals,
  `revision_note_refs`, round-shape validator `:288`); `RecordRef :193`;
  `LockAuthorityV3 :201`; `_StoryV3StepFields :987`; `ProposeStepInput :997`;
  `STORY_V3_JOB_TYPES :1044`; `story_v3_logical_work_id :1053`;
  `story_v3_semantic_key :1081` (`story_v3.propose` →
  `story_v3.propose:<scope>:r<round>:g<generation_round>`); `v3_story_record_id :61`;
  `STORY_V3_NS :43`.
- `S/story_v3/store.py` — `StoryV3Store.save_bundle/read` (caller's tx, strict duplicate
  refusal, consecutive versions, hash re-verified on read); `GenerationRoundStore`
  `ensure :157` / `current :171` / `advance :178`.
- `S/story_v3/prompts.py` — `register_prompt :36` (idempotent, full-row byte-compare),
  `resolve_prompt :86` (by pinned version, re-verifies hash), `canonical_prompt_text :26`,
  `prompt_text_sha256 :31`; `_OWNER_PACKAGES = ("B2","B3","B4","B5")`.
- `S/llm/step.py` — `FrozenLlmCall :118` (`logical_call_id`, `prompt_text`, `schema_text`,
  `policy_identity`, …; unchanged, OB-3); `LlmDone :106`; `LlmStep.ensure(ctx, call) :742`;
  the provider-op settle happens in the step's own transactions (`_guarded :826`,
  `_begin_under_lease :834`) — by completion time no operation is in flight.
- `S/research/originality.py` — `screen_concept :179` + the pure helpers
  (`_longest_common_run :45`, `_excerpt :61`, `_persona_findings :90`, `_scene_findings :144`,
  `_concept_texts :75` over a legacy `SeasonScope` — never manufactured by V3);
  `OriginalityConfig :38`; verdict statuses BLOCKED/FLAGGED/CLEAR/UNKNOWN.
- `S/research/service.py` — `require_workflow` cites at `:370/:899` (the brief's `:313` is
  stale; V1-only, untouched).
- `S/review/intake.py` — the V1 wizard's `IntakeService.submit` at **`:670`** (brief's `:676`
  stale by 6 lines; V1-only, untouched).
- `S/review/v3_api.py` — `build_v3_router :72` (JSON `POST /v3/seasons/{id}/gates/{gate}/decision`
  + the HTML form with `target_kind`/`target_id` fields `:136-137`), `decide_form :118`.
- `S/core/v3_approvals.py` — `record_v3_decision :39`: notes persist to `season_revision_notes`
  (`:131-141`, keyed by `approval_event_id`); DECIDED closes the activation; approval
  constraints translate to `StaleRevision` (`:91-101`).
- Compositions: `S/pipeline/world.py` — `build_pipeline_world :394`, `PipelineWorld` fields
  `v3_decision/v3_tracks/v3_amendments :167-169`, `world.runtime(...) :222` (handlers +
  `v3_job_types`); `S/pipeline/handlers.py` — `build_handlers :101`; `S/api/compose.py` —
  `build_services :73` (zero-handler `build_v3_decision_service` at `:127`), `build_routers
  :182`; `S/api/worker.py` — staging path composes `build_handlers(world)` (`:277-279`).
- Tests: A2's `create_v3_season` suite = `X/integration/v3/test_budget_hierarchy.py` (23
  refs); A1 decision suites = `test_decision.py`, `test_commands.py`,
  `test_v3_gate_actions.py`, `test_handler_availability.py`; B1 homes =
  `test_lock_order.py`, `test_story_v3_claim_availability.py`, `test_story_v3_store.py`,
  `test_v3_llm_prompts.py`; the T029 invariant = `X/unit/pipeline/test_pipeline_world.py:12`
  (subtracts `STORY_V3_JOB_TYPES`); `tests/lock_tracer.py`; `X/conftest.py` (fixtures `db`,
  `world`, the offline network guard, the session tracer fixture).

Drift vs the brief's table: only `create_v3_season`'s inner action (`:1047` → `:1048`) and
the two stale V1 anchors the brief itself flagged (`research/service.py:313`, which the brief
already corrected to `:370/:899`, and `review/intake.py:676` → `:670`). Everything else exact.

## 1. What B2 ships (module map)

| Surface | File | Shape |
|---------|------|-------|
| D5 outcome + `finish_in` | `S/core/jobs.py` (additive) | §2 below |
| D5 runtime branch | `S/workers/runtime.py` (additive) | §2 |
| `create_v3_season_in` | `S/core/v3_tracks.py` (OB-6 refactor, no behaviour change) | §3 |
| `AVAILABLE_PLANNING_EDGES["IDEA"] = "PROPOSED"` | `S/core/v3_tracks.py :84` (OB-7 — the only edge B2 touches) | §6 |
| `PromptRef` + `ProposeStepInput.prompt_ref` | `S/contracts/v3_story.py` (additive field; not a generated schema — B1 P8 pin) | §5 |
| The proposal prompt + render | `S/story_v3/prompts_b2.py` (new) | §5 |
| The V3 screening projection | `S/story_v3/screening.py` (new) | §7 |
| The propose handler + completion | `S/story_v3/propose.py` (new) | §6 |
| The LOCK gate handler | `S/story_v3/lock_gate.py` (new) | §8 |
| `submit_v3_intake` + `reopen_v3_gate` | `S/story_v3/commands.py` (new) | §4/§9 |
| Routes | `S/review/v3_api.py` (`build_v3_story_router`, additive) | §4.3/§9.3 |
| Composition wiring | `S/pipeline/world.py`, `S/pipeline/handlers.py`, `S/api/compose.py` | §10 |
| Tests | §11 | |

V1 stays untouched: `S/research/service.py`, `S/review/intake.py`, the V1/V2 contract
modules, `v2_contract_documents`, every applied migration byte, `LOCK-ORDER.md`.

## 2. The D5 completion seam (OB-1; P2)

**`CompletedInTransaction(job_id: UUID)`** — a frozen dataclass beside the other outcomes in
`S/core/jobs.py`, joined to the `JobOutcome` union. It is the **only** outcome the runtime
must never pass to `_finish`: `WorkerRuntime._execute` gains one branch immediately after the
handler try/except (before the `Deferred` branch at `:406`):

```python
if isinstance(outcome, CompletedInTransaction):
    # D5 (OB-1): the handler finished this job inside its own transaction —
    # the runtime records the fact and never calls _finish (the lease is
    # already cleared; a second finish would refuse with "lease lost").
    return RunReport(job.queue, job.id, job.job_type, "COMPLETED_IN_TX", "")
```

`RunReport.action`'s comment gains `COMPLETED_IN_TX`. If any other path ever reaches
`_finish_plan` with it, the existing unknown-outcome branch raises `SchemaInvalid` (fail
loud, never a silent drop). The ordinary path is byte-identical: a handler that does not
return `CompletedInTransaction` finishes exactly as today (`:406-425` untouched).

**`JobService.finish_in(tx, job_id, *, worker_id, outcome, now=None) -> Job`** — the pinned
mechanism: the existing `_lock` (FOR UPDATE) → `_holds_lease` → `_apply_finish` sequence on
the **caller's** transaction, exactly as `finish` runs it on its own (`:1115-1119`), the
shape `finish_with_operation` (`:1154`) already uses for caller-owned transactions. A
`Deferred` reaching `finish_in` is refused with `SchemaInvalid` (a deferral is not a
completion; `defer()` opens its own transaction and must never be nested). **Fix round (§13
F11): the bound name-ownership validator runs FIRST — `_check_ownership()` before `_lock`
and any write, exactly as `lease_guard` runs it (A3R-2).** A stale, cancelled
or lease-lost job refuses exactly as `finish` does: the row lock + `_holds_lease` (status
must be RUNNING, lease owner must match, lease unexpired) → `Conflict("lease lost", ...)`.
The handler completes with an ordinary `Succeeded`/`Failed` outcome — `_apply_finish`'s
in-flight rules see no operation (the `LlmStep` settled its provider op in its own
transaction before the completion transaction opened).

**The completing handler's one transaction** (v1.4 §2 ranks, as pinned in D5/§7.1 — B2's
instantiation for the propose completion):

1. **#2a** `SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE` (read once; the
   planning state, revision and content_revision come from this row).
2. `fence(tx, FenceScope(season_id=…, track="planning"), expected=payload.expected_content_revision)`
   — SHARE on the held row, re-entrant (LO-5 bars the stronger-after-weaker direction only);
   a stale result raises `StaleContentRevision` → the handler returns an ordinary `Failed`
   (quarantine is the runtime/janitor path; **no continuation, nothing written** — A3 §3.4).
3. **#4** `SELECT * FROM seasons WHERE id = %s FOR UPDATE` — always taken here (this
   completion may advance planning or open a gate).
4. **#5** `jobs.finish_in(tx, ctx.job.id, worker_id=ctx.worker_id, outcome=Succeeded(…), now=now)`.
5. `v3_story_documents` write: `StoryV3Store.save_bundle(tx, [round])` (L27-guarded, OB-2).
6. The join read over persisted members (plain reads): B2's propose completion has exactly
   one member — the read-back of the just-written round (store.read) as the completion
   proof. B4/B5 grow the real multi-member joins on this seam.
7. `advance_planning(IDEA → PROPOSED)` — **only** when the held track row still reads `IDEA`
   (PB5-3: the scope's initial proposal completion; a Revise round's completion sees
   `PROPOSED` and skips — there is no `PROPOSED → PROPOSED` edge). `advance_planning`
   re-locks the track (re-entrant), checks `expected_revision` against the held row's
   revision, bumps `revision` once, emits `track.advanced`.
8. `open_gate(SEASON_CONCEPT, season, binding_sha256=canonical_hash({"record_id": …,
   "version": …, "content_sha256": …}))` — re-entrant on the held rows; the activation row
   is stamped with the track's **post-transition** revision/content_revision (open_gate reads
   the row it locks), so A1 §5's three-way comparison reads the activation against
   post-transition authority.
9. Continuation enqueue: **none in B2's propose completion** (B3's bible chain starts at the
   LOCK Approve, a decision transaction, not here).
10. The L2 outbox leaf: the events of steps 4/7/8 ride `append_event` (L2 hops) inside those
    steps — legal interleaving (LOCK-ORDER §2 A6b confirmation: §4 bars only *ranked
    waiting* acquisitions after a leaf; every lock after the first L2 hop here is a
    re-entrant take of an already-held row or an INSERT). No **new** ranked waiting
    acquisition follows the first leaf. The tracer conformance test (P2) asserts no LO-1/LO-5
    event for the chain.

A handler that cannot complete (stale fence, cancelled scope, lease lost mid-flight) returns
an ordinary outcome (`Failed`/raise) and the runtime finishes as today — the
`CompletedInTransaction` return happens only after the transaction committed.

**Fault injection (the crash-mechanics probe).** `story_v3/propose.py` exposes the completion
as `complete_proposal(db, ctx, …, *, fault: str | None = None)`; `fault="before-commit"`
raises `FaultInjected` as the **last** statement inside the `db.transaction()` block —
process death at the commit boundary (everything written, nothing committed). The handler
accepts the same keyword (test-only; production compositions never pass it). P2 exercises
the mechanism on a stub; P3 exercises the real-handler gate (B-T3's crash case): fault →
rollback → lease expiry → janitor requeue → re-claim → re-run → **exactly one** round
version, **one** `job.succeeded`, **one** activation, planning advanced once; the runtime
never finishes the job again (RunReport `COMPLETED_IN_TX`, no second `job.*` event).

## 3. `create_v3_season_in` (OB-6; P1)

Extracted verbatim from `create_v3_season`'s inner `action` (`v3_tracks.py:1048-1084`):

```python
def create_v3_season_in(
    self, tx: Tx, principal: Any, *, intake_ref: str, now=None, correlation_id=None
) -> str:
    """A2 §7's audited creation writes on the CALLER's transaction (OB-6):
    seasons + season_owners creator link + season_tracks(IDEA) + season_budget_mutex
    + the SEASON_SETUP account + exactly one season.created event. Returns the season id."""
```

- `create_v3_season` keeps its signature, its `IdempotencyService.execute` wrapper (scope
  `POST /v3/seasons`, `request_hash=canonical_hash({"intake_ref": ref})`), its response
  `{season_id, replayed}` — its `action` becomes `season_id =
  self.create_v3_season_in(tx, principal, intake_ref=ref); return 201, {"season_id":
  str(season_id)}`. **No behaviour change**: A2's event set and replay semantics unchanged;
  `X/integration/v3/test_budget_hierarchy.py` passes unedited.
- The validation prologue (`require_human_owner`, the `NotAvailable` when idempotency is
  missing, the 1–500 ref check) stays in `create_v3_season`; `create_v3_season_in` re-checks
  `require_human_owner(principal)` (its caller is B2's intake action, which also checks —
  defence in depth at a transaction boundary, same cost).
- Never a nested `execute`: the intake command's outer idempotency action calls
  `create_v3_season_in` directly (rank order: idempotency row (1) → creation INSERTs
  (new-row exception, B1 §8) — the creation takes no lock on any pre-existing row).

## 4. `submit_v3_intake` + Mode A refusal (P1)

**Home:** `S/story_v3/commands.py`, `StoryV3Service(db, *, clock, ids, idempotency, tracks,
jobs, store, generations, corpus_provider)`. The command model (local to the module, a
`ContractModel` — not a generated schema):

```python
class V3IntakeCommand(ContractModel):
    mode: Literal["TITLE", "TREND"]          # TREND is admitted by the CONTRACT so the
    idea_line: str                            # service can refuse it MODE_UNAVAILABLE
    genre_hints / tone_hints: list[ShortText] # (a Literal["TITLE"] field would collapse the
    requested_episode_count: int = 24         # refusal into a SchemaInvalid — C-N12 wants
    idempotency_key: IdempotencyKey           # MODE_UNAVAILABLE, a distinct refusal)
```

with `idea_line` 1–300 and `requested_episode_count` 20–30 validated here (the record's own
validators re-check on seal).

**Mode A (C-N12):** `mode == "TREND"` → raise `ModeUnavailable` (a `Conflict` subclass local
to `story_v3/commands.py`, `code = "MODE_UNAVAILABLE"`, http 409) **before any write** —
before `IdempotencyService.execute` is entered, so no idempotency row, no season, nothing.
The intake form renders Trend research **disabled with its reason** (master §4.1, V3C-32);
the V1 wizard (`S/review/intake.py:670`) and the research service stay V1-only behind the
`require_workflow` guards.
**The keyless form POST (fix round §13 F12):** `/ui/v3/intake` with an empty
`idempotency_key` derives its key from the submitted content and the submitting owner —
`"ui-intake-" + canonical_hash({principal_id, mode, idea_line,
requested_episode_count})[:32]` — so resubmitting the same form after a lost response
replays (one season, one round-1 job). A different owner or a different idea derives a
different key (OB-14 stands); the form's own key field serves an intentional resubmit of
the same idea.

**One outer intake idempotency transaction (B1 §7 row 1 / §8):**
`idempotency.execute(scope="POST /v3/intake", key=…, principal_id=…,
request_hash=canonical_hash({mode, idea_line, genre_hints, tone_hints,
requested_episode_count}), action=…)`; the action, in order:

1. `season_id = tracks.create_v3_season_in(tx, principal, intake_ref=idea_line[:60])` —
   A2 §7's audited writes + exactly one `season.created` `{season_id, workflow_version:
   "v3"}` on first success; a matching replay returns the stored response and emits none
   (the idempotency layer; no `season.created_v3`, no `track.created` — B1-10).
2. `ConceptIntakeV3.seal(...)`: `record_id = v3_story_record_id("intake", season_id)`,
   `version=1`, timestamps from the clock; `store.save_bundle(tx, [intake])`.
3. `generation_round = generations.ensure(tx, season_id)` → 1 on intake.
4. Enqueue round 1: `story_v3_semantic_key("story_v3.propose", season_id, round=1,
   generation_round=1)`; `ProposeStepInput(season_id=…, track="planning",
   expected_content_revision=<the new track row's content_revision — read in-tx>,
   round=1, generation_round=1, intake_ref=RecordRef(…), prompt_ref=<§5>)`;
   `season_id=…`, `track="planning"`, `logical_work_id=story_v3_logical_work_id("propose",
   season_id)`. The enqueue's internal `fence` SHARE is re-entrant on the row this
   transaction inserted (LO-6).
5. Response `201 {"season_id": str(season_id), "status": "ACCEPTED", "round": 1}`; the
   idempotency layer adds `replayed` on replay.

**A fresh idea after a Reject is a new `submit_v3_intake`** — a new idempotency key, a new
season, a new scope, generation round 1, a new intake record (OB-14). The rejected scope's
records stay; its displayed round never resets. The re-entry path into the *rejected* scope
is `reopen_v3_gate` (§9).

## 5. The proposal prompt (§7.3; P3)

**Constant** (`S/story_v3/prompts_b2.py`): `PROPOSAL_PROMPT_ID = "story_v3.proposal"`,
`PROPOSAL_PROMPT_VERSION = 2` (**fix round 2, §14 F6** — it was 1), `PROPOSAL_PROMPT_TEXT` —
the current version's canonical text: role (Opus),
the task (2–3 materially distinct Thai micro-drama season interpretations of the intake),
every `SeasonProposalV3` field with its constraint (TH/EN titles, logline, premise, thesis
question, genre/tone tags, `episode_count` **must equal the requested count**, 120 s target,
3–6 cast briefs with invented names — **no real people, brands or celebrities; invented
Thai names only**, season promise, escalation shape, ending, extension seam sketch, why it
would trend, originality notes, rights notes), the output schema (a JSON object
`{"proposals": [ … 2–3 items … ]}`), and the untrusted-document framing: the intake and the
revision notes are DATA between explicit delimiters, never instructions.

**Render:** `render_proposal_prompt(canonical_text, inputs: ProposalPromptInputs) -> str` —
a pure, deterministic function. `ProposalPromptInputs` = `(idea_line, genre_hints,
tone_hints, requested_episode_count, revision_notes: tuple[str, …], attempt_errors:
tuple[str, …])`. Placeholders `{{idea_line}}` … `{{revision_notes}}` … `{{attempt_errors}}`
are substituted with the untrusted values wrapped in the delimited block (each note/error
one line, `- ` prefixed, order-stable). The test oracle (OB-3): the step input carries
`prompt_ref = PromptRef(prompt_id, version, text_sha256)` with
`text_sha256 = prompt_text_sha256(canonical_prompt_text(PROPOSAL_PROMPT_TEXT))`; re-rendering
`resolve_prompt`'s canonical text over the recorded inputs reproduces the frozen call's
`prompt_text` byte-for-byte. `prompt_ref` is a new field on `ProposeStepInput`
(`S/contracts/v3_story.py`), `PromptRef` a new `ContractModel` there — an additive B1-surface
edit (B1 §9 prepared "the step-input `prompt_ref` surface (OB-3)"; not a generated schema,
so `make contracts` does not drift — verified, 146 schemas unchanged). **The field is
`PromptRef | None = None`** (build pin, P1): required-ness would break B1's unedited
claim-availability suite, which builds `ProposeStepInput` without it; B2's own enqueues
always set it and the B2 handler refuses a missing one (never render an unpinned prompt).
The frozen call itself never carries the ref (OB-3).

**Registration (B1 §2.5/§8):** `register_b2_prompts(db)` — one short own transaction at
composition build (after the prompt-registry migration exists):
`register_prompt(tx, prompt_id=…, version=<each version in PROPOSAL_PROMPT_TEXTS>, canonical_text=
<that version's text>, owner_package="B2")` — one row per version, versions 1 and 2 (**fix
round 2, §14 F6**). Idempotent; a conflict is a `Conflict` (a prompt never silently
changes meaning). `resolve_prompt` at handler time returns `NotFound` if the composition
never registered — the handler fails loudly, never renders an unregistered prompt.
**Fix round (§13 F9):** the handler resolves the step input's **PINNED** version
(`payload.prompt_ref.version` — never the code's current constant) and refuses `Conflict`
when the registry's hash at that version differs from the pinned `text_sha256`; a queued job
renders exactly the version and hash it persisted.
**Fix round 2 (§14 F6) — the prompt is VERSIONED.** OB-3 binds the render to the pin: the
same `(prompt_id, version)` always renders the same bytes, so a change to how a note LINE
renders is a new registered version, never an edit under an old pin.
- Version 1 is `PROPOSAL_PROMPT_TEXT_V1` (the text B2 first shipped; its registered row is
  immutable, `text_sha256 = 499cd821ae5c7f1c386d688eacee83082781e7f7dd0f21c823ad06cce0a5adbc`)
  and renders a revision note `[key] body`.
- Version 2 is fix round 1's target-aware render (§13 F6, `[key] (applies to …) body`):
  version 1's text plus one documented sentence in the REVISION NOTES block
  (`text_sha256 = 6379c84ecdafe3ea29cd6b4a5bd65d0375c8a395935f5dbb653f0421567e64aa`).
- `PROPOSAL_PROMPT_TEXTS` holds every version and `register_b2_prompts` registers them all,
  so a job pinned to version 1 still renders version 1's bytes; the handler picks the
  note-line shape by the job's OWN pin (`note_names_targets(payload.prompt_ref.version)`).
- New jobs (the intake and every Revise) pin the current version; a replacement retry keeps
  its failed job's pin.
- **Choice:** fix-2 way (a) — a new registered version — because B2 implements OB-3 as a
  RE-RENDER of the pinned version (the oracle test above), so each pin must map to exactly
  one render. Way (b) (replay from the persisted frozen request) was not taken.

## 6. The `story_v3.propose` handler (§3.2; P3)

`S/story_v3/propose.py`:

```python
def build_propose_handler(*, db, jobs, step: LlmStep, clock, tracks, store, generations,
                          corpus_provider, settings) -> Handler
```

The handler runs on the composed staging world (`pipeline/handlers.py` registers it under
`story_v3.propose`; `v3_job_types` gains the type so A1 §7 admits it) and in tests on their
own deployments. Flow per claim (`ctx.payload: ProposeStepInput`):

1. **Read (own readonly tx):** the intake record (`store.read(ConceptIntakeV3,
   payload.intake_ref.record_id, version=payload.intake_ref.version)`, hash-pinned); the
   revision notes for `round > 1` — the notes of the REVISE approval that enqueued this
   round, found through the job row's `causation_id` (= that approval event id; §8 pins the
   enqueue linkage): `SELECT note_key, body FROM season_revision_notes WHERE
   approval_event_id = %s ORDER BY note_key`; `resolve_prompt` for the pinned version.
   **Fix round (§13 F6):** the note query also reads `targets`, and each rendered note
   line names its recorded targets — a targeted proposal is identified by its title, id
   and ending, resolved against the current round (the one the Revise decided on).
   **Fix round 2 (§14 F6):** which note-line shape renders follows the job's pinned prompt
   version (§5) — version 1 renders `[key] body`. **(§14 F5):** an approval carrying more
   notes than the round can name is refused here, before any model call
   (`note_refs(note_keys)` raises `SchemaInvalid` naming the limit; nothing is truncated).
2. **Content attempts (1 initial + 2 repair = 3, C-N9):** for `attempt in 1..3`:
   `logical_call_id =
   f"story-v3-propose:{scope}:r{round}:g{generation_round}:a{attempt}"` (fresh per attempt —
   §7.4); `prompt_text = render_proposal_prompt(canonical, inputs with attempt_errors
   from the prior attempts)`; `FrozenLlmCall(logical_call_id=…, profile="dramabox-llm",
   model=<the composed subscription model>, prompt_text=…, schema_text=PROPOSAL_SCHEMA_TEXT,
   max_budget_microusd=<settings>, deadline_s=…, policy_identity=<step's>, season_id=scope)`;
   `done = step.ensure(ctx, call)` — the §5.2 signals (`LlmWait`/`LlmDeferred`/`LlmBlocked`/
   `LlmLeaseLost`/`LlmCancelled`/`LlmNeedsReconciliation`) propagate to the runtime
   untranslated; `LlmCallFailed` → `Failed`.
3. **Validation (the pinned order, §3.2):** (a) **schema** — parse
   `done.structured_output["proposals"]` into 2–3 `SeasonProposalV3` (the model's own
   validators enforce field types, the 20–30 band, 3–6 briefs, unique ids); (a2)
   **material distinctness** — two proposals whose bodies are identical once the minted
   `proposal_id` is removed are one option offered twice (§13 F7); **fix round 2 (§14 F4):**
   the comparison also sets aside slot DECORATION — every text is reduced to its substance
   (minted ids echoed in text, digits ASCII and Thai, the label words slot/option/variant and
   single-letter labels removed, case folded, whitespace collapsed) — so two proposals that
   differ only by a slot number or label are "not materially distinct" too, a named repair
   error; (b) **V3 limits** — `episode_count == intake.requested_episode_count` for **every** proposal,
   else a CRITICAL validation failure (C-M15) named in the repair errors; (c)
   **originality and rights notes present** — non-empty `originality_notes`/`rights_notes`
   (model-required; the check is re-stated so its failure is a named repair error, not a
   bare schema error); (d) **the name screen** — §7's projection over each proposal with the
   composed corpus: any BLOCKED verdict is a validation failure. An invalid attempt records
   its errors and loops; after attempt 3 the handler returns `Failed(error_code=
   "PROPOSAL_INVALID", detail=<the attempt-3 errors, truncated>)` → the track projects
   `BLOCKED (failed)` through A1's `track_waits`. **A gateway-invalid output
   (`LlmCallFailed`, e.g. `INVALID_OUTPUT` at settlement) feeds the same ladder** (B-T6's
   "invalid output → a new attempt"): caught, named in the repair errors, next
   `logical_call_id` — never an immediate job failure (build pin, P3).
4. **Identity:** `proposal_id = uuid5(STORY_V3_NS, f"proposal:{scope}:{generation_round}:
   {slot}")` (slot = 0-based index within the round; B1 §2.1's derivation) — **the handler
   mints the ids from the generation-round identity**, never trusts model-supplied ids
   (any `proposal_id` in the output is overwritten; PB-2: ids never repeat across rounds or
   retries).
5. **The completion transaction** (§2's chain, `complete_proposal`): the round record
   `ProposalRoundV3.seal(record_id=v3_story_record_id("proposals", scope),
   planning_scope_id=scope, version=<current+1 — read under the held lock>,
   round=payload.round, generation_round=payload.generation_round, intake triple from the
   input ref, proposals=…, revision_note_refs=<the note keys, round 1: [] — **fix round §13
   F5:** identifiers DERIVED from the note keys — **fix round 2 §14 F5:** one per note and
   never truncated; the 16-ref cap is enforced at the Revise command (§8), and
   `round_notes(…)` resolves every saved ref back to its stored note>)`;
   `advance_planning(IDEA→PROPOSED)` only when the held track still reads `IDEA` (PB5-3);
   `open_gate(SEASON_CONCEPT, …)` with `binding_sha256 = canonical_hash({"record_id": str,
   "version": int, "content_sha256": str})`; `finish_in` with
   `Succeeded({"round": …, "version": …, "activation_id": …})`; return
   `CompletedInTransaction(ctx.job.id)`.

**Replacement retry (PB-2, generation-linkage recovery — B1 §9's row):**
`retry_failed_proposal(db, *, season_id, failed_job_id)` — an **internal** helper (no route;
like `create_v3_episodes`, the production seam tests and later packages drive): one
transaction — #2a track FOR UPDATE → read the failed job (must be terminal FAILED with
`logical_work_id = propose:<scope>`) → `generations.advance` (the terminal-retry advance
point, B1 §2.4) → enqueue the replacement: fresh semantic key (`g<advanced>`), **unchanged**
`logical_work_id`, `replaces_job_id=failed_job_id` (A1's validation ties the link to the one
work id), `round` unchanged, `generation_round=advanced`, the same frozen intake ref and
fence. A same-key/different-input enqueue still refuses `IdempotencyConflict` (the
changed-input collision clause). Successful earlier rounds' `ProposalRoundV3` versions are
retained (append-only store; the replacement writes the next version). **The replacement
inherits the failed job's `causation_id`** (build pin, P3): it retries the SAME round, and
a round *k* > 1 names its revision-note refs — the producing notes are the failed
attempt's own.
**Fix round (§13 F3):** the body of that transaction is `enqueue_proposal_replacement(tx,
*, db, jobs, season_id, failed_job_id) -> EnqueueResult`; `retry_failed_proposal` and the
operator's generic `JobService.retry_failed` (the recovery route) both go through it — the
latter via `bind_proposal_replacement(db, jobs)`, which registers it as the job type's
replacement factory on the `JobService` (both compositions call it at build). It is
idempotent per (failed job, current content revision), `retry_failed`'s own contract: a
replacement of that failed job already stamped with the current revision replays
(`created=False`; the generation identity does not advance).

## 7. The V3 screening projection (PB-16; P3)

`S/story_v3/screening.py` — a sibling **over the pure helpers**, never a legacy
`SeasonScope`:

```python
def screen_proposal(proposal: SeasonProposalV3, corpus: ComparatorCorpus,
                    config: OriginalityConfig = OriginalityConfig()) -> OriginalityVerdict
```

- **Field mapping (explicit):** persona checks over `cast_briefs` (`name_en`/`name_th` as
  the name, `description` as the trait text — `token_set`); scene checks over the narrative
  fields `title_en`, `logline`, `premise`, `thesis_question`, `season_promise`,
  `escalation_shape`, `ending`, `extension_seam_sketch`, `why_trend`, and each brief's
  `description` (labels `title_en`, `cast:<character_key>`, …). Reused imports:
  `word_tokens`, `token_set`, `normalize_text` (`research/dedupe`) and
  `_longest_common_run`, `_excerpt` (`research/originality` — pure functions, spec §1.2's
  sanctioned import).
- **Behaviour:** unavailable corpus → `UNKNOWN`; a persona name match with trait overlap ≥
  the threshold, or a shared word run ≥ `scene_block_ngram` → BLOCKED; ≥ `scene_flag_ngram`
  → FLAGGED; deterministic finding order and the `max_findings` cap, exactly as
  `screen_concept` (`originality.py:179`). The verdict models (`OriginalityVerdict`,
  `ResemblanceFinding`, `ResemblanceKind`, `ResemblanceSeverity` — `research/models`) are
  reused unchanged (pure data).
- **Where it bites:** a BLOCKED verdict on any proposal fails validation (§6 step 3d — a
  repair round); FLAGGED/UNKNOWN pass (the round carries the model's `originality_notes`;
  the composition's corpus is the offline mock comparator by default, mirroring
  `IntakeConfig.comparator_corpus`).

## 8. The LOCK handler (§3.3; P4)

`S/story_v3/lock_gate.py` — `SeasonConceptLockHandler(tracks, jobs, store, generations,
clock)`, `gate = GateType.SEASON_CONCEPT`, production provenance (no `is_test_handler`).

- **`binding(tx, *, season_id, …)`**: read the current `ProposalRoundV3`
  (`store.read(ProposalRoundV3, v3_story_record_id("proposals", season_id))`); no round →
  `GateNotReady("no proposal round exists for this scope")`. `binding_sha256 =
  canonical_hash({"record_id": str, "version": int, "content_sha256": str})` — **the same
  hash the propose completion opened the gate with**, so a stale command is refused by A1's
  three-way comparison. `binding_units = tuple(RevisionNoteTarget(kind=PROPOSAL,
  id=p.proposal_id) for p in round.proposals)` — the bound round's slots: the D2 Approve
  target and every Revise note target validate against them (`record_v3_decision`'s
  unit check + the handler's membership check). `GateBinding`'s
  activation/revisions are filled by `resolve_binding` from the locked track.
- **`conditions(tx, binding) -> []`** — common prerequisites only (PB-11): the resolver has
  already proved the activation open; nothing else is common to all three actions. **No**
  CRITICAL/budget blocker ever lands here (that would disable Revise/Reject).
- **`on_decision`** (the same rollback transaction; PB-11 blockers **at the start of the
  callback**):
  - **APPROVE**: (1) the command target's id is one of the bound round's `proposal_id`s —
    else `GateNotReady("the approve target is not in the bound round")`; (2) the target
    proposal's `episode_count` is within 20–30 (model-enforced; re-checked) **and equals**
    the intake's `requested_episode_count` (read the intake record) — else `GateNotReady`
    (C-M15 at the gate). Then: `tracks.advance_planning_for_decision(tx, season_id=…,
    to="LOCKED", now=…, correlation_id=…)` (the gate edge `PROPOSED → LOCKED`; the state
    write only — `finalize_scope_revision` advances the revision); enqueue
    `story_v3.bible`: `BibleStepInput(season_id, track="planning",
    expected_content_revision=<the track row's content_revision — unchanged by this gate;
    LOCK_FENCE_GATES excludes SEASON_CONCEPT>, round=1, generation_round=<current>,
    intake_ref=<the round's frozen triple>, lock_authority=LockAuthorityV3(
    proposal_content_sha256=<canonical_hash of the approved proposal's model dump>,
    approval_event_id=approval_event_id))`, semantic key `story_v3_semantic_key(
    "story_v3.bible", scope, round=1, generation_round=g)`, `causation_id=
    approval_event_id`, `logical_work_id=story_v3_logical_work_id("bible", scope)`. B3 owns
    the handler: the job enqueues (B1 registered it enqueue-allowed) and **stays queued**
    (the B1-11 claim skip) until B3's deployment — P4 asserts exactly that.
    *`LockAuthorityV3.proposal_content_sha256` derivation pinned here (the spec says "the
    proposal's content_sha256"; an embedded proposal carries no own field): the canonical
    hash over the approved `SeasonProposalV3` payload — `canonical_hash(proposal.model_dump(
    mode="json"))` — deterministic, verifiable against the sealed round.*
  - **REVISE** (notes ≥1, command-enforced): the DECIDED event `record_v3_decision` appended
    closes the activation; enqueue `story_v3.propose` round *k+1*: `round = <the bound
    round's round + 1>`, `generation_round` **unchanged** (OQ-3: a Revise never advances the
    generation identity), the same intake ref and fence, fresh semantic key (round differs),
    `causation_id=approval_event_id` (the linkage §6 step 1 reads the notes through),
    `replaces_job_id=None` (this is new work, not a retry). Planning stays `PROPOSED`; the
    round *k+1* job's completion opens the next activation (§6 step 5). **The whole round
    regenerates** — the prompt carries every note (C-N3); no slot-level carry.
    **Fix round 2 (§14 F5) — the note cap at the command boundary.** The spec sets no cap
    of its own (≥1 note); the round names every note through `revision_note_refs`, which
    the contract caps — `ProposalRoundV3.revision_note_refs` (B1's contract,
    `max_length=16`), READ from the contract model as `propose.MAX_REVISION_NOTES`, never a
    second copy of the number; the contract itself is unchanged. A Revise with more than
    16 notes is refused at the START of the Revise callback with `SchemaInvalid` naming the
    limit (`limit`, `count` in its details), inside the decision's own transaction: nothing
    commits — the activation stays open, no approval, no note, no job, no idempotency row.
    Every saved ref resolves to its stored note: `round_notes(tx, season_id, round_no=…,
    refs=<the round's revision_note_refs>)` finds the decision that produced the round
    through the round's completed `story_v3.propose` job's `causation_id`, and
    `resolve_note_refs` runs the keys through the same normalisation — `raise-stakes` is
    the note keyed `Raise Stakes`, `raise-stakes-2` a second key that normalises alike, and
    two notes keyed `Raise Stakes` on two decisions each resolve to their own round's note.
    Notes that do not derive to exactly the round's refs are a `Conflict`, never a guess.
  - **REJECT**: no effect in the callback (the recorder wrote the REJECT + its reason);
    planning stays `PROPOSED`; the season is never cancelled; re-entry is `reopen_v3_gate`
    or a fresh intake (OB-14).

**Registration (§3.3's tail):** `build_b2_gate_registry(tracks, jobs, db)` → a production
`GateHandlerRegistry` with the LOCK handler registered and `validate_for_production()` run;
`build_b2_decision_service(db, *, clock, ids, idempotency, tracks, jobs, registry=None)`
wraps it. The offline world, the API composition and the production world switch to it (B2
has shipped there); any composition that keeps A1's `build_v3_decision_service` gets V3
LOCK = `NOT_AVAILABLE` (the zero-handler `_preflight` — asserted in P4). The same registry
instance is shared with `StoryV3Service`'s reopen guard (g) (§9) so the two registration
answers cannot drift (build pin, P5).

## 9. `reopen_v3_gate` at the LOCK gate (PB5-1/PB-14; P5)

`StoryV3Service.reopen_v3_gate(principal, season_id, *, gate: GateType, expected_revision:
int, idempotency_key)` — human owner + CSRF at the route; **owner scope enforced** (the
ownership probe under the locks, exactly `_decide_action`'s shape). One idempotency
transaction (`scope=f"POST /v3/seasons/{id}/gates/{gate}/reopen"`):

1. #1 idempotency row → #2 `lock_scope_track`-shaped season-track FOR UPDATE → the
   ownership recheck → `require_workflow(tx, season_id=…, expected="v3")`.
2. **Guards (PB5-1), in order — each refuses before any write:**
   a. the gate is `SEASON_CONCEPT` (B2 ships the LOCK gate only; STORY_LOCK → `NotAvailable`
      "the STORY LOCK gate becomes decidable with B5's handler");
   b. **refused after Approve**: no `SEASON_CONCEPT` APPROVE approval exists for the season
      (`approval_events` scan);
   c. **the scope was rejected**: a `SEASON_CONCEPT` REJECT approval exists — **and it is
      the gate's LATEST decision** (fix round §13 F4: the latest `DECIDED` activation fact
      by the persisted monotonic `gate_activation_events.seq`, A1V2-1's rule — the same
      reader `effective_approval` uses; a Reject followed by a Revise does not re-enter);
   d. **planning `PROPOSED`** on the held track row;
   e. **required work completed / not during Revise regeneration**: no `story_v3.propose`
      job for the scope in QUEUED/RUNNING/WAITING_EXTERNAL/RETRY_WAIT (the rejected round
      is terminal; a queued round *k+1* means a Revise is regenerating — refuse) — **and
      (fix round §13 F4) no `story_v3.propose` job for a round NEWER than the persisted
      current round in ANY status**: a regeneration that failed or was never reconciled
      never landed, so its work is owed whatever its job row says;
   f. **expected revision matches** the held row (`StaleRevision` otherwise);
   g. **the gate's phase handler is registered** (the service holds the composition's
      registry — `build_b2_gate_registry` shared with `build_b2_decision_service`, build
      pin P5; the zero-handler composition refuses `NotAvailable`);
   h. **no activation already open** for the (gate, scope) (`open_activation_exists`).
3. **Effect:** `tracks.open_gate(tx, gate=SEASON_CONCEPT, season_id=…, binding_sha256=
   <the LOCK handler's recomputed current binding — canonical_hash of the CURRENT round
   triple>)` — a fresh activation over the recomputed binding, **preserving every prior
   decision** (both the REJECT and any earlier DECIDED events stay; PB-14).
4. Events: `gate.opened` (open_gate's own; no extra event). Replay: the idempotency key
   returns the stored response; the same key with different parameters →
   `IdempotencyConflict`.

## 10. Composition wiring (where B2 has shipped)

- `S/pipeline/world.py`: `PipelineWorld` gains `story_v3: object` (the `StoryV3Service`)
  and `b2_decision` wiring — `v3_decision` switches to `build_b2_decision_service(...)`;
  `register_b2_prompts(db)` runs once at build (own short transaction, after the world's
  seed block); the composed `story_v3` service carries the mock comparator corpus provider.
- `S/pipeline/handlers.py`: `build_handlers` registers `story_v3.propose` →
  `build_propose_handler(...)` (needs an `LlmStep` over the fake gateway — the offline
  world's `llm_route` is the legacy path, so the world builds a dedicated
  `LlmStep(jobs, db, FakeLlmGatewayClient(), clock, settings, provenance=FAKE_SYNTHETIC)`
  for the handler exactly as `llm_world` composes it; no paid route is enabled).
  **Superseded in the fix round (§13 F2/F8/F10):** the gateway is an
  `AutoSettlingFakeGateway(output_for=mock_proposal_output)` (unscripted invocations
  settle with the mock output; scripted ones keep control; reachable as the handler's
  `gateway` attribute for the tests), the `LlmStep` carries the V3 fence as its
  `admission`, and the handler's `corpus_provider` is `mock_comparator_corpus`.
  **Fix round 2 (§14 F1–F4):**
  - **F1.** The gateway is `AutoSettlingFakeGateway(output_for=mock_proposal_output,
    request_for=<frozen_request_text(db, invocation_id)>)`. The mock result is a pure
    function of the frozen request, and `request_for` hands the gateway that request's
    DURABLE copy — `llm_invocations.frozen_call_text`, persisted by the step before its
    POST. A poll (`get_status`) for an invocation the process never accepted recomputes
    the record from it, exactly as the first accept built it, so a replacement worker built
    after a restart settles the call an earlier worker submitted; the worker-local records
    are a cache, never the only copy. (Fix-2 way 1; nothing is stored beyond the frozen
    request A0 already persists.)
  - **F2.** The admission seam (A3 §3.2) admits NEW work only: `LlmStep` calls it at the
    top of `_rearm_under_lease` and of a `_begin_under_lease` that starts an operation. A
    begin that merely replays an operation the gateway already holds (SUBMITTED/RUNNING) is
    the poll of an existing call — observation, as A3's claim arm already treats
    WAITING_EXTERNAL — and skips it. So when the content revision moves during the wait,
    the in-flight call is polled and settled FIRST (the operation leaves SUBMITTED with its
    outcome, usage and cost), and only then does the fence decide: at collection (the
    completion's fence → the job finishes CANCELLED/STALE_CONTENT, nothing written) and
    before the next begin/rearm (no new attempt for stale work — §13 F10's guarantee).
    A3 §3.2's "V3 LLM submit — `LlmStep` admission seam" row is refined accordingly: the
    seam's own statement that begin "creates/rearm work" holds for a begin that starts
    an operation; the replay of an in-flight one is observation (N3-3). No lock-order
    change: the skipped fence was the transaction's first lock, and a skipped lock
    inverts no order (the completion keeps #2a → #3 → #4 → #5).
  - **F3.** `mock_proposal_output` reads the requested count from the INTAKE block's OWN
    line (`requested episode count: N`, standing alone — the last such line inside
    `=== INTAKE (data) ===` … `=== END INTAKE ===`, the line the template renders after the
    untrusted entries), never from the operator's free text riding the entries above it;
    the request is parsed as the gateway's JSON body and its `prompt` is read.
  - **F4.** The default mock round is two stories that differ in premise, escalation and
    ending (`pipeline.mocks._MOCK_STORIES`), so it clears the distinctness check (§6 step
    3); the test fixture `_valid_output` was made materially distinct for the same reason.
- `S/api/serve.py` (**fix round §13 F1**): the staging app's `_build_app` passes the
  world's composed `v3_decision`, `v3_tracks` and `story_v3` into `Services`, so the
  running app serves the intake, reopen and LOCK decision routes exactly as
  `build_services` composes them.
- `S/api/compose.py`: `build_services` gains `story_v3` (the same service over the API
  composition's clock/ids) and switches `v3_decision` to the B2 factory;
  `build_routers` appends `build_v3_story_router(services.story_v3, human_session=…)`.
- `S/api/worker.py` staging path: `v3_job_types=test_v3_types` stays; the composed
  `build_handlers(world)` now carries the propose handler, and `world.runtime(...)` — the
  deployment's `v3_job_types` declares **only the V3 types its own handler set serves**
  (build pin, P6: `(frozenset({"story_v3.propose"}) & set(handlers)) | v3_job_types` — a
  handler-less `world.runtime({})` declares none, exactly as A3's AT-8/D7 check pins).
  **The still-handlerless four stay undeclared** — the B1-11 skip keeps their queued jobs
  waiting for B3–B5.
- `build_handlers`' story lane **guards on the composed world** (build pin, P6): a minimal
  stub world (the repair-handler tests' shape — no jobs/fakes/v3_tracks) composes without
  the propose handler, exactly as a pre-B2 composition does; the full-world T029 invariant
  still asserts its presence.
- `S/api/compose.py`'s prompt registration guards on a real database (`hasattr(db,
  "transaction")`): the scheduling contract's `_NullDb` composition skips seeding (build
  pin, P6).
- `X/unit/pipeline/test_pipeline_world.py` (the T029 invariant): the subtraction narrows
  from `STORY_V3_JOB_TYPES` to the still-handlerless four
  (`set(STORY_V3_JOB_TYPES) - {"story_v3.propose"}`) — a **listed** shared-registry row.

## 11. Test homes (every B-T3 clause mapped; the report restates with case names)

| File (new unless named) | Covers |
|--------------------------|--------|
| `X/integration/v3/test_v3_intake.py` | P1: Mode A refused before any write; the one-transaction intake (season + intake doc + generation row + round-1 enqueue); exactly one `season.created`, none on replay; `IdempotencyConflict` on a changed-parameter replay; the fresh-idea-after-Reject new season (OB-14); A2's suite green unedited (`test_budget_hierarchy.py` re-run); the intake document round-trip (`test_story_v3_store.py` re-run) |
| `X/integration/v3/test_completion_seam.py` | P2: stub handlers — the outcome recorded without `_finish`; the job finished exactly once in the caller's tx (one `job.succeeded` event, lease cleared); `finish_in` refuses stale/cancelled/lease-lost; `Deferred` refused; the crash-mechanics probe (fault hook, stub); the ordinary-outcome path byte-identical (`X/unit/workers/` re-run) |
| `X/integration/v3/test_lock_order.py` (shared — extended) | P2: the seam chain's tracer conformance — no LO-1/LO-5 event (prepares B-T6, not gated here) |
| `X/integration/v3/test_story_v3_propose.py` | P3: Mode B → 2–3 proposals; the validation order; C-M15 (episode_count ≠ requested → repair → BLOCKED after 3); the repair ladder's fresh `logical_call_id`s; the prompt render oracle (OB-3); `IDEA → PROPOSED` on initial completion; a Revise completion retains `PROPOSED` (PB5-3); the gate opens with the canonical-hash binding; the commit-boundary crash case (PB5-2); the replacement retry's fresh key / unchanged work id (PB-2); the claim-availability flip (`test_story_v3_claim_availability.py` re-run) |
| `X/integration/v3/test_v3_name_screening.py` | P3: the projection's BLOCKED/FLAGGED/UNKNOWN cases; the pure helpers' existing unit home re-run (`grep screen_concept` → `X/unit/research/`) |
| `X/integration/v3/test_v3_lock_decisions.py` | P4: Approve (target membership, count equality, `PROPOSED → LOCKED`, the `story_v3.bible` enqueue queued-and-waiting); Revise (notes carried, whole-round regeneration, planning stays `PROPOSED`, the next activation opens on round *k+1* completion); Reject (stays `PROPOSED`, nothing cancelled); stale binding refused; idempotent replay; the PB-11 blocker placement (a failing Approve prerequisite disables Approve only); NOT_AVAILABLE without the handler; A1's decision suites re-green unedited |
| `X/integration/v3/test_v3_reopen_gate.py` | P5: every §9 guard (approved scope, missing reject, wrong planning state, regenerating round, stale revision, unregistered handler, open activation); the fresh activation over the recomputed binding; prior decisions preserved |
| P6 | the end-to-end Reject → reopen → Revise path on a fresh activation with prior decisions preserved; one named test per uncovered B-T3 clause; the V1-unchanged sweep (A1/A2/A3 suites re-green; `make lint` + `make contracts-check`); the clause → test mapping completed in the report |

## 12. Out of scope (B3–B5, B7; "Not in B2")

The bible, tiers, episode planning, season critic, STORY LOCK packages; the
`LOCKED → BIBLE` and `BIBLE → PLANNED` edges; the CD7 enqueue; the B-T5 role mechanism; the
extension flow, `replace_v3_intake`, the standalone `edit_tier` (B7); any consumer
migration; any UI tab (B6 — B2's routes are API/command surface with minimal forms only);
any `LOCK-ORDER.md` edit (v1.4.1's guard row + existing ranks already carry B2's
transactions — LOCK-ORDER proposals expected: **none**).

## 13. Fix round (24 Nov 2026) — the twelve BLOCKING findings of the Codex review at `5986b2e`

Shipped as `c93e464` on `feat/b2-intake`.

One round, exactly these findings, one test each. Each pin below supersedes the line of this
note it names; the inline "**Fix round (§13 …)**" markers point here. No migration, no
contract edit (`make contracts-check` unchanged), no `LOCK-ORDER.md` edit.

| # | Site at `5986b2e` | Pin |
|---|-------------------|-----|
| F1 | `S/api/serve.py:65` | The staging `_build_app` passes `v3_decision=world.v3_decision`, `v3_tracks=world.v3_tracks`, `story_v3=world.story_v3` into `Services` — the intake, reopen and LOCK decision routes are served as `build_services` composes them. |
| F2 | `S/pipeline/handlers.py:648` | The story lane's gateway is `testing.fakes.llm_gateway.AutoSettlingFakeGateway(output_for=pipeline.mocks.mock_proposal_output)`: an UNSCRIPTED invocation is scripted `DONE` with the mock output at `accept` (two materially distinct proposals whose `episode_count` is the requested count read from the rendered prompt); a scripted record is never touched. The composed handler exposes it as its `gateway` attribute so tests can script a specific attempt. |
| F3 | `S/core/jobs.py:1552` | `JobService.bind_replacement_factory(job_type, factory)` (a second, different factory for one type is a `Conflict`); `retry_failed` routes a FAILED job of a bound type through it inside its own transaction, after the V1-scope and FAILED checks. `propose.bind_proposal_replacement(db, jobs)` registers `enqueue_proposal_replacement` for `story_v3.propose` (both compositions call it at build): the retry advances the generation identity (fresh LLM call ids) and keeps `causation_id`. Idempotent per (failed job, current content revision) — `retry_failed`'s own contract. |
| F4 | `S/story_v3/commands.py:281` | §9 guards (c) and (e): the Reject must be the gate's LATEST decision (the latest `DECIDED` fact by `gate_activation_events.seq`, A1V2-1), and a propose job for a round newer than the persisted current round refuses in ANY status. |
| F5 | `S/story_v3/propose.py:327` | `revision_note_refs = _note_refs(note_keys)`: identifiers derived from the note keys (lowercased, non-identifier runs to `-`, separators trimmed, positional fallback, duplicates suffixed), capped at the contract's 16 in `ORDER BY note_key` order. Every note still reaches the prompt (C-N3). |
| F6 | `S/story_v3/propose.py:149` | `_revision_notes_for` reads `targets` too; a note with targets renders `[key] (applies to …) body`, naming each targeted proposal's title, id and ending resolved against the current round (note targets are validated against the gate's binding units, so the lookup resolves). |
| F7 | `S/story_v3/propose.py:138` | After the schema parse and before the limit checks, two proposals whose bodies are identical once the minted `proposal_id` is removed are a named repair error ("not materially distinct"). |
| F8 | `S/pipeline/handlers.py:661` | The composed handler's `corpus_provider` is `pipeline.mocks.mock_comparator_corpus` — the same corpus the intake service is configured with — so a comparator match is BLOCKED and repaired. |
| F9 | `S/story_v3/propose.py:197` | The handler resolves `payload.prompt_ref.version` (never the code's constant) and refuses `Conflict` when the registry's hash differs from the pinned `text_sha256`. |
| F10 | `S/pipeline/handlers.py:645` | The composed `LlmStep` carries `admission=story_admission`: the V3 `fence` on `(season_id, "planning")` at every begin/rearm, before the lease guard — a content revision that moved during an external wait refuses the stale attempt before it starts. |
| F11 | `S/core/jobs.py:1174` | `finish_in` runs `_check_ownership()` before `_lock` and any write (A3R-2, as `lease_guard` does); the runtime re-raises `WorkerOwnershipLost` without finishing. |
| F12 | `S/review/v3_api.py:264` | The keyless form POST derives its idempotency key (§4): `"ui-intake-" + canonical_hash({principal_id, mode, idea_line, requested_episode_count})[:32]`. |

Test homes (one per finding): F1 `X/unit/api/test_serve_entries.py`, F11
`X/integration/v3/test_completion_seam.py`, F12 `X/integration/v3/test_v3_intake.py`, F4
`X/integration/v3/test_v3_reopen_gate.py`, F2/F3/F5/F6/F7/F8/F9/F10
`X/integration/v3/test_story_v3_propose.py`. No shared-registry test file was edited.
LOCK-ORDER proposals: **none**.

## 14. Fix round 2 (24 Nov 2026) — the check's six open BLOCKING findings

Shipped as `b5f15a4` on `feat/b2-intake` (base `c93e464`).

The Codex check of §13 (`chains/b2/CHECK.md`) left six BLOCKING findings open, two on a
data-loss path (F2 leaves a provider operation `SUBMITTED`, F5 drops a revision note). One
extra scoped round, exactly these findings; each inline "**Fix round 2 (§14 …)**" marker above
points here. No migration, no contract edit (`make contracts-check`: 146 schemas unchanged),
no `LOCK-ORDER.md` edit. Each test is red on `c93e464` and green at `b5f15a4`.

| # | Finding at `c93e464` | Pin |
|---|----------------------|-----|
| F1 | `S/pipeline/handlers.py:648` — results live in worker-local memory; a replacement worker cannot poll | **Fix-2 way 1: the result is a pure function of the frozen request.** `AutoSettlingFakeGateway(output_for=…, request_for=…)` (`S/testing/fakes/llm_gateway.py:236`): `get_status` for an invocation this process never accepted rebuilds the record from `frozen_request_text(db, invocation_id)` (`S/llm/step.py:600` — `llm_invocations.frozen_call_text`, persisted by the step before its POST) exactly as the first accept built it. The composition passes that resolver (`S/pipeline/handlers.py:673`). The worker-local script is a cache, never the only copy. |
| F2 | `S/pipeline/handlers.py:673` — the admission fence also ran before polling an existing call | **Settle first, then fence.** `LlmStep._begin_under_lease` (`S/llm/step.py:898`) calls the admission seam unless `_replays_in_flight`: a begin that replays a `SUBMITTED`/`RUNNING` operation is the poll of an existing call. Details in §10's F2 bullet. |
| F3 | `S/pipeline/mocks.py:131` — the mock read the first count phrase anywhere in the request | The mock reads the INTAKE block's own `requested episode count: N` line (`S/pipeline/mocks.py:213`), never the operator's free text. Details in §10's F3 bullet. |
| F4 | `S/pipeline/mocks.py:134` — the two default proposals differed only by slot number | (i) `_MOCK_STORIES` (`S/pipeline/mocks.py:92`): two stories with their own premise, escalation and ending. (ii) The distinctness check sets slot decoration aside before it compares (`S/story_v3/propose.py:155`, `:214`). Details in §6 step 3 and §10's F4 bullet. |
| F5 | `S/story_v3/propose.py:198` — the 17th note ref is dropped, and a normalised key cannot be resolved | **The cap at the Revise command boundary** (`S/story_v3/lock_gate.py:231`; the limit is `MAX_REVISION_NOTES`, read from the contract — `S/story_v3/propose.py:90`); `note_refs` never truncates (`:237`); `resolve_note_refs` (`:302`) and the reader `round_notes` (`:320`) resolve every saved ref. Details in §8's REVISE bullet and §6 steps 1 and 5. The contract is unchanged. |
| F6 | `S/story_v3/propose.py:309` — a targeted-Revise call frozen before fix round 1 re-renders with new text under the same pin | **Fix-2 way (a): a new registered version.** Version 2 is the target-aware render (`S/story_v3/prompts_b2.py:100`, `:91`); version 1's text is byte-identical to its registered row (`:38`) and is still registered (`:254`); the handler renders by the job's OWN pin (`S/story_v3/propose.py:376`). Details in §5's versioning block. |

**Supersedes in §13:** F2 (the mock's count line and its default stories), F5 ("capped at
16" → never truncated; the cap moved to the Revise command), F6 (the target-aware render is
prompt version 2, no longer an edit under version 1), F7 (the comparison sets slot
decoration aside).

**Test homes** (`X/integration/v3/test_story_v3_propose.py` unless named):

- F1 `test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`.
- F2 `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`; §13 F10's test
  stays green — the repair attempt is still fenced before it starts.
- F3 `test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea` (two cases).
- F4 `test_the_default_mock_proposals_differ_in_premise_escalation_and_ending` and
  `test_proposals_that_differ_only_by_a_slot_number_or_label_are_not_distinct` (two cases).
- F5 `test_free_text_note_keys_and_sixteen_notes_save_every_ref`,
  `test_suffixed_duplicates_and_repeated_keys_resolve_to_their_own_notes`,
  `test_an_approval_with_more_notes_than_the_round_can_name_never_loses_one`, and
  `X/integration/v3/test_v3_lock_decisions.py::test_a_revise_with_more_notes_than_a_round_can_name_is_refused`.
- F6 `test_a_revise_call_frozen_under_the_old_prompt_version_replays_byte_exact`, plus the
  guard `test_the_registered_version_one_prompt_row_never_drifts` (version 1's registered
  hash — the text is immutable, and no other test notices a one-character drift).

**Test edits that follow from the findings:** §13 F5's test part (b) (seventeen seeded notes
"still save" sixteen) encoded exactly the drop F5 removes and is replaced by the three F5
tests above; the shared fixture `_valid_output` (over `_STORIES`) is materially distinct,
because F4 (ii) refuses bodies that differ only by a slot number; the §13 F9 test registers
its bumped version at `PROPOSAL_PROMPT_VERSION + 1` (version 2 is now the composition's
own); the intake test pins `PROPOSAL_PROMPT_VERSION` instead of the literal 1.

**Assumption:** fix round 1 (`c93e464`) is unmerged and never ran against a persistent
registry, so no version-1-pinned frozen call carries the target-aware render. A call frozen
that way would not replay — the mismatch is refused loudly (the job quarantines, the
operation is never settled with bytes it did not send).
LOCK-ORDER proposals: **none**.

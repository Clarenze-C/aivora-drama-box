# B4 design note: `story_v3.plan_episode`, the continuity state, the episode critic, translation, and B-T5's restricted planning role

**Version 1.1, 27 Nov 2026 (v0.1 = P0; v0.2 = the P0.5 and P0.6 as-built notes, §12; v0.3 = P1 as
built, §2.6, §4.1 and §4.3; v0.4 = P2 as built, §3.2–§3.4, §4.1, §15 and §16; v0.5 = P3 as built,
§5.1–§5.4, §14 and §16; v0.6 = P4 as built, §8, §8.1, §9, §14 and §15; v0.7 = P5 as built, §1, §9, §14 and §15; v0.8 = P6 as built, §6, §14 and §15; v0.9 = P7 as built, §11, §14 and §15; v1.0 = P8 as built — a test-only package: §15, the clause maps and their split; v1.1 = the fix round on `8ebf1c8`, §18).**
Author: GLM (P0, written with the diff — before any code; no critique step).**
Base: `46637e0ea46a9b8ac042036762b7b99adb21562f` (the shipped `feat/b3-bible` head — B3's fix-round
commit; worktree `.scratch/b4-episode`, branch `feat/b4-episode`). Not committed; the build's
authority — updated before every commit, each edit listed in `b4-build-REPORT.md` under
"Design-note edits".

Sources: `b4-build-brief.md` (the whole requirement list, Steps 0 and the packages);
`phase-B-spec.md` v0.7 (§1/§2/§2.1/§2.2/§2.4/§5.1/§5.2 step 4 + §7.1's joins/§5.4/§5.5/§6.1/§7/§9/
§11 B4 row/§12 B-T5 + B-T6/§13/§15/§16/§20); `B1-design-note.md` v0.4 (§2.1/§2.3/§2.4/§2.5/§5/§6/§8/
§9); `B2-design-note.md` v0.2 (§0/§2/§5/§6/§10/§13/§14); `B3-design-note.md` v0.7 and
`b3-build-REPORT.md`; `chains/b2/{REVIEW,FIX1_FINAL,CHECK}.md`, `chains/b2fix2/REVIEW.md`,
`b2-fix2-REPORT.md`, `chains/b3/{REVIEW,FIX1_FINAL,CHECK}.md`; `phase-b-v07-REPORT.md` "Build
readiness"; `LOCK-ORDER.md` v1.4.1; `DECISIONS.md` (§"Phase B" OB rulings; 24 Nov 16:20Z, 17:58Z,
20:55Z; 25 Nov 11:00Z, 19:50Z); `B5-design-note.md` (§0, §1 call sites, §3.2, §4, the OR-4/OR-5
rulings — the hand-off only); the code at base.

**B4 owns no migration.** Tail re-audit at base (`git ls-files microdrama | grep -E
'migrations/[0-9]' | sort | tail -4`): `0080_v3_story_documents.sql`,
`0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql` —
B1's four, nothing after (0084 is B5's). Everything B4 persists into already exists. The restricted
role comes from test fixtures only. If a migration or a generated-contract change seems needed:
stop, NEEDS RULING.

`S/` = `microdrama/src/microdrama/`, `X/` = `microdrama/tests/`. Line numbers are at base
`46637e0` unless a later section says otherwise.

---

## 0. Step-0 anchor sweep (at `46637e0`) and the drift against the brief

The brief's anchor table was verified by its drafter at `888e25c`; B3's fix round (`46637e0`) moved
the files it touched. **258 checks: 229 exact, 29 misses.** Every miss was re-found by grep:

| Surface | Brief (`888e25c`) | At base (`46637e0`) |
|---|---|---|
| `S/story_v3/bible.py` | `complete_bible :707-827` (the advance `:799`, the round-1 branch `:812`, the fault hook `:821-822`), `enqueue_bible_replacement :833`, `bind_bible_replacement :904` | `complete_bible :707-833`; the advance **`:805`** (`payload.round == 1 and track["planning_state"] == "LOCKED"` — the fix round's condition), the round-1 branch **`:818`**, the fault hook **`:828`**, `enqueue_bible_replacement :839`, `bind_bible_replacement :910`. `_enqueue_episode_one :662-704` exact |
| `S/story_v3/bible_critic.py` | `finding_summary :156`, `has_blocking :172`, `critique_bible :479` | `:162`, `:178`, `:523` (the fix round added `BIBLE_CAST_KEY_COLLISION`) |
| `S/story_v3/tiers.py` | `:222` | `:236` and `:275` (the fix round rewrote `effective_tier_table`) |
| `S/pipeline/handlers.py` | `build_handlers :101`, the story lane `:625-736`, `story_admission :651-666`, `story_gateway :681-684`, `story_step :685-695` (`admission=` `:694`), the three handlers `:696-736` | **`build_story_gateway :101`** (the fix round's one builder), `build_handlers :135`, the lane **`:659-758`**, `story_admission :684-699` (`payload: V3ScopedStepInput = ctx.payload` `:694` — exact), `story_gateway = build_story_gateway(db)` **`:704`**, `story_step :705-715` (`admission=story_admission` **`:714`**), `story_handler :716-731`, the bible handler `:735-743`, the profile handler `:748-756` |
| `S/pipeline/world.py` | the reconciler's bare `FakeLlmGatewayClient()` `:404`, `build_pipeline_world :409`, B3's block `:627-650` | the reconciler is built over `build_story_gateway(db)` (**`:393-412`** — the fix round's repair; no bare client remains), `build_pipeline_world :415`, the `v3_job_types` literal **`:273-277`** (three types), B2/B3's block **`:633-655`** |
| `S/config.py` | `Settings :43-46` | exact (`:43`, `model_config` `:46`; the sweep's needle was wrong) |
| `X/conftest.py` | `runtime_login :127-139`, `runtime_dsn :141-144` | `:128-140`, `:142-144` |
| `X/integration/v3/test_story_v3_bible.py` | the continuation pins `:175-197`, `:313`, `:428`, `:447`, `:855`, `:1012` | the first five exact (`:197` is the absence pin B4 flips); `:1012` → **`:1061`** (`test_three_invalid_outputs_fail_the_job_and_write_nothing`) |
| `X/integration/v3/test_b3_end_to_end.py` | `_composed :74-80` (exact); the QUEUED pins `:261`, `:269`, `:349`, `:439`, `:560` | `:260-261`, `:269`, `:526` (the reconciler case) and — in the tier cases — wherever a completed bible leaves `plan(1)` QUEUED; the brief's `:349`/`:439`/`:560` are off by the fix round's two added cases. P4 narrows `_composed`, so every pin stays as written |
| `S/llm/step.py` | `LlmStep :708` (`admission :725`); the seam's contract `:737-748`; the seam condition `:898-899` | `LlmStep :708` exact; `admission` is a constructor parameter (`:725`) stored at **`:749`**; the contract comment `:737-748` exact; the seam condition `:898-899` exact |

**Exact, no drift** (the rest of the table): `S/core/jobs.py` (every anchor),
`S/workers/runtime.py`, `S/core/v3_tracks.py`, `S/core/v3_gates.py`, `S/core/v3_approvals.py`,
`S/contracts/v3_story.py`, `S/story/prompts.py`, `S/story/script_maker.py`, `S/story_v3/demands.py`,
`prompts_b3.py`, `promote_profile.py`, `propose.py`, `lock_gate.py`, `store.py`, `prompts.py`,
`S/api/compose.py`, `S/api/serve.py`, `S/api/worker.py`, `S/review/v3_api.py`,
`S/testing/fakes/llm_gateway.py`, `S/pipeline/mocks.py`, the seven B-T5 tables, every other test
anchor.

### The twenty-two facts, each re-verified at base and its handling

| # | Fact (re-verified at `46637e0`) | B4's handling |
|---|---|---|
| 1 | B3 enqueues `story_v3.plan_episode(1)` UNPINNED (`bible.py:662-704`; `PlanEpisodeStepInput :1045-1050` has no pin) | §1: three optional pins on the step input, stamped at `_enqueue_episode_one` and at every continuation B4 enqueues (P1, P4, P5) |
| 2 | `test_story_v3_bible.py:197` pins the absence; `test_b3_end_to_end.py::_composed` composes the full handler set and pins `plan(1)` QUEUED | `:197` flips to a presence pin (P1); `_composed` drops `story_v3.plan_episode` with a comment (P4) — both listed rows |
| 3 | The lane gateway answers by call kind from line 1 (`mocks.py:490-504`) | §4: three markers, three `_DISPATCH` entries; B2's and B3's kinds unchanged (P1) |
| 4 | The architect mock is the hardest in the family | §4 pins its arithmetic; `test_v3_episode_prompts.py` proves the band at n = 1 and n > 1; the 30-episode chain proves it end to end (P7) |
| 5 | A plan round is PER EPISODE; `payload.round` is not a round identity | §9: the round's identity is the shared `causation_id`, never `payload.round`; the carrier carries the membership |
| 6 | `story_v3.season_critic` is handlerless and unpinned | §9: B4's terminal continuation enqueues it UNPINNED with `logical_work_id` and the semantic key the brief names; it stays QUEUED in every composition; the hand-off site is in the report |
| 7 | `retry_failed` without a factory re-enqueues the failed generation | §10: `story_v3.plan_episode` binds a replacement factory in both compositions that bind B3's |
| 8 | The runtime turns handler exceptions into `Failed`/`CANCELLED` | §8: the crash probe is the direct call of the fault-enabled real handler on a claimed context |
| 9 | The admission seam runs before a TERMINAL replay (`step.py:898-899`) | **P0.5 item 1** fixes it in the shared step before B4's handler is built on it (§12) |
| 10 | The scheduler's reconciler used a bare `FakeLlmGatewayClient()` | Re-verified: B3's fix round already builds it over `handlers.build_story_gateway(db)` (`world.py:393-412`); B4's kinds ride it through `_DISPATCH` (P1) and `test_b4_end_to_end.py::test_the_reconciler_reconstructs_b4_calls` extends the fix's test (P8). The two defects the fix left — provenance (P0.6 item 1) and the fabricated accept (P0.6 item 2) — are §12's rows 6 and 7 |
| 11 | `v3_job_types` is a literal; the T029 subtraction a literal | P4: both move — `{"story_v3.propose", …, "story_v3.plan_episode"} & set(handlers)`; the subtraction narrows to `{"story_v3.season_critic"}` — listed rows |
| 12 | `story_admission` reads only the scope and the content revision | B4's handler rides the composed `story_step` unchanged (`handlers.py:684-699`, `:714`) |
| 13 | `CriticReportV3` can represent an episode report (`:717-746`) | §7: B4 persists `critic:<scope>:<n>`; a clean episode persists an honest empty report |
| 14 | `ContinuityStateV3` names its pack version; `verify_binding_continuity :883-914` binds them | §3/§5: one continuity version per pack version, written in the same completion; the loader refuses a state whose source is not the current predecessor pack (named error, P2) |
| 15 | No planning DB role exists; `md_runtime` is the precedent (`M/0034:494-509`; `X/conftest.py:128-144`) | §11: fixture-created role, no migration |
| 16 | The seven forbidden tables exist; one view, one `SECURITY DEFINER` function, neither over a forbidden table | §11: the view/function guard re-derives both facts from the catalog at test time |
| 17 | `Settings` is `frozen=True, extra="forbid"`; `from_env` reads booleans through `flag()` | P6: one field, one line |
| 18 | A frozen `logical_call_id` re-frozen with different bytes is refused (`step.py:957-962`) | §2.6: no clock-, version- or record-id-derived value in any B4 prompt; the frozen schemas use only F-b's keywords |
| 19 | `BLOCKED (failed)` needs a `logical_work_id`; same-instant jobs share `created_at` | Every B4 enqueue carries its work id; tests order jobs through `b3_support.jobs_in_enqueue_order` |
| 20 | B1's `_pack_rules` already enforces much of B-T6-f | P3's tests drive the CRITIC and the HANDLER with model-valid packs; the critic's re-statements of model rules are proved on `model_construct` records |
| 21 | The V2 leak check is inline code (`script_maker.py:540-545`) | §6 rule 6 imports `_normalized_text` and re-states the loop over the V3 pack's own text |
| 22 | B3's fix round landed between the brief and this base | The drift table above; `chains/b3/FIX1_FINAL.md` and `CHECK.md` exist and were read — their lessons are **L23–L25** (the report's lessons table) |

---

## 1. The step-input pins and the round carrier (OB-3; readiness (3); PB-4)

`S/contracts/v3_story.py` — the only edit to B1's record module, both additive and optional:

| Step input | Field | Lands | Role |
|---|---|---|---|
| `PlanEpisodeStepInput` | `prompt_ref: PromptRef \| None = None` | P1 | the architect call |
| `PlanEpisodeStepInput` | `translation_prompt_ref: PromptRef \| None = None` | P1 | the translation call |
| `PlanEpisodeStepInput` | `critic_prompt_ref: PromptRef \| None = None` | P1 | the LLM episode critic call |
| `PlanEpisodeStepInput` | `repair_origin: CriticRepairOrigin \| None = None` | P5 | the round carrier, field 1 |
| `PlanEpisodeStepInput` | `authorized_episode_numbers: tuple[int, …] = ()` | P5 | the round carrier, field 2 |

Optional for the reason B2 and B3 pinned (required-ness breaks B1's unedited
`test_story_v3_claim_availability.py`, which builds the input without them). **B4's own enqueues
always set all three pins, and B4's handler refuses a missing one before any model call** — the critic
pin too, while the switch is off, so switching it on later never finds an unpinned job. A pin whose
`prompt_id` is not the call's own is refused the same way (`SchemaInvalid`); a pin whose hash is not
the registry's at the pinned version is `Conflict` (§2.6). Step inputs are not generated schemas:
`make contracts-check` stays 146 / 118 / 190.

**The carrier** mirrors `SeasonCriticStepInput`'s pair (`:1053-1069`): `authorized_episode_numbers`
is distinct, each 1–8999 (the same validator), and a model validator refuses a carrier with ONE of
the two fields set — **both or neither**. Neither = the initial round, whose membership is `1..N`
by the LOCK authority (N = the approved proposal's `episode_count`). The carrier is the ceiling
OR-4 names (B5 note §"OR-4 → A"): B4's join re-plans every member of the set; B5's single join
decides, under the scope lock at each member's completion, whether the next eligible member is
required (§9 names the seam).

**As built (P5).** `PlanEpisodeStepInput.repair_origin: CriticRepairOrigin | None = None` and `authorized_episode_numbers: tuple[int, …] = ()` (`S/contracts/v3_story.py`), with three model rules: the set is distinct and each number 1–8999 (the same validator as `SeasonCriticStepInput`'s); **both or neither** — a carrier with ONE of the two set is refused; and a NEW named rule this build pins — **a job's own episode is one of its round's authorized episodes** (a carrier that does not authorize the job it rides cannot be enqueued). The model does NOT refuse a later round without its carrier (`round` > 1, both fields empty): such a job still loads and completes — the JOIN fails closed at its completion and the job's result names why (§9) — so a job enqueued before the carrier existed can never become unloadable. No generated schema changes (146 / 118 / 190).

---

## 2. The three prompts (§7.3, PB-6) — `S/story_v3/prompts_b4.py`

| Prompt | `prompt_id` | Version | Model role | Called |
|---|---|---|---|---|
| the architect | `story_v3.architect` | 1 | **Opus** (master §10.1: the episode builder) | once per content attempt that writes a pack |
| the translation | `story_v3.translation` | 1 | **Sonnet** (master §10.1) | once per translation try |
| the episode critic | `story_v3.episode_critic` | 1 | **Opus** by default — the master lists no role for it (pending ruling) | once per content attempt that passes the deterministic critic, when the switch is on |

All three are **B4's** (`owner_package='B4'`, inside the registry's CHECK vocabulary) and
**versioned from their first commit** (`*_PROMPT_TEXTS: dict[int, str]`; `register_b4_prompts`
registers every version): a change to how a pinned prompt renders is a new registered version, never
an edit under an old pin. Each call freezes its own `schema_text` (canonical JSON).

### 2.1 The call shape

The unmetered pilot shape B2/B3 use: `profile="dramabox-llm"`, `max_budget_microusd=1_000_000`,
`policy_identity=None` (the step fills its expected identity, AD5-1), `season_id=<scope>`. Deadlines:
the architect **300 s** and the translation **300 s** (the two largest documents in the flow — the
translation carries every line twice); the critic 180 s. `logical_call_id`s (§7.4: a new content
attempt gets a new one; transport recovery reuses it):

- `story-v3-plan-episode:<scope>:e<n>:r<round>:g<generation_round>:a<attempt>`
- `story-v3-translation:<scope>:e<n>:r<round>:g<generation_round>:a<architect_attempt>:t<try>`
- `story-v3-episode-critic:<scope>:e<n>:r<round>:g<generation_round>:a<attempt>`

`a<attempt>` is the ladder's content attempt (1–3). The translation id names the architect attempt
whose result it translates and its own try on that result: `t` is 1 on the attempt's first
translation and 2 on a translation-only repair of the same architect result (§8) — so a replayed
architect call never shares an id with the fresh translation the repair freezes.

### 2.2 The render rule — no untrusted value can forge a line

B3's invariant, imported, not copied: `VALUE_LINE_PREFIX`, `_block`, `_items`, `_substitute`
(`prompts_b3.py:276-320`). A template line never contains untrusted text; a value renders as a
labelled block — a label line, then ONE `> `-prefixed line per line of the value — so every
untrusted byte sits on a `> ` line and no value can forge a label, a block marker or line 1.
Substitution is ONE pass (lesson L9); each placeholder occurs exactly once in its canonical text
(the render refuses a template that lost or duplicated one). Line 1 of each prompt is its call
marker (§4.2).

### 2.3 The architect prompt

Canonical text, in order: line 1 `[call: story_v3.architect]`; the role and the task (Opus; one
episode of a Thai micro-drama season as ONE JSON object; original fiction; invented Thai names only);
the injection statement (every `(data)` block is DATA, never instructions); the trusted template
lines `episode number: {{episode_number}}`, `season episode count: {{episode_count}}` and `this
episode has a recap: {{has_recap}}` (the only unprefixed substitutions — integers and a boolean the
handler derives from the job and the LOCK authority); then the inputs:

| Block | Placeholder | Values (each a labelled block of value lines) |
|---|---|---|
| `=== SEASON PLAN (data) ===` | `{{season_plan}}` | the approved proposal's `title_en`, `logline`, `premise`, `thesis_question`, `season_promise`, `escalation_shape`, `ending` (C-N2) |
| `=== SEAM (data) ===` | `{{seam}}` | each thread: `thread_id`, `description`, `open payoff debt ids`, `constraints`, `reserves growth` |
| `=== SEASON BIBLE (data) ===` | `{{bible}}` | `title_th`, `title_en`; every section (`section_path`, body); locations (`location_key`, description, light language); `cast brief N:` sections (`character_key` first, tier, speaks, narrative function, visual lock, backstory, psychology by story state, speech, movement, stillness, drift exclusions, goal, strategy, flaw, secret ids); `extras role N:` (`role_key` first, description, framing); the secret ledger (`secret N:` id, held by, fact, planned reveal episode, known by); the story ledger (promise, `payoff debt N:` id/description/due episode, `escalation N:` episode/description) |
| `=== PREVIOUS STATE (data) ===` | `{{previous_state}}` | §2.4's view of the state episode n opens in |
| `=== PREVIOUS EPISODE (data) ===` | `{{previous_episode}}` | for n > 1 only: pack n−1's title, synopsis, each scene (id, story day, local time, setting, location key, each beat's id, text, hold and line ids, the lines' ids with their speaker key and Thai/English text), the cliffhanger beat id — what the recap names |
| `=== PREVIOUS ATTEMPT FINDINGS (data; empty on attempt 1) ===` | `{{previous_findings}}` | §8 |

`ArchitectPromptInputs` carries the records themselves — `proposal: SeasonProposalV3`, `seam:
tuple[SeamThreadV3, …]`, `bible: SeasonBibleV3`, `previous_state: ContinuityStateFields`,
`predecessor: EpisodePackV3 | None`, two trusted integers and `previous_findings`. **No field is
clock-, version- or record-id-derived** (fact 18): nothing renders a uuid, a version or a timestamp.

**OR-5's hand-off (B5 note §"OR-5 → A").** The architect render HAS a previous-findings block, so
B5's later rounds may carry a Revise's notes there as value lines, behind a
`revision_approval_event_id` carrier B5 adds; B4's v1 text needs no change.

### 2.4 The previous state as the model sees it — KEYS, and the `SAME` / `@k` references

**The fact that forces this section.** B1's continuity state and B1's pack carry demand IDS, never
keys (`ContinuityCharacterV3 :303-309`, `WardrobeRefV3 :551-554`, `PropRefV3 :545-548`), and a
uuid5 has no inverse. A character, an extras role or a location is still nameable — its key is the
bible's — but an OUTFIT, an APPEARANCE STATE or a PROP first named by a pack is not: nothing
persisted remembers its key. So the state view names characters, roles, locations, secrets and
debts by key (through the bible's cast index, §3), and offers each outfit, appearance-state list and
prop the previous state holds as a REFERENCE the wire cites back:

| In the PREVIOUS STATE block | In the wire (§3.1) | Resolved by the handler to |
|---|---|---|
| `character N:` — key, tier, `outfit: SAME keeps it` or `outfit: (none)`, `appearance states: SAME keeps them` or `(none)`, location key, known secret ids, end psychology | wardrobe entry `outfit: "SAME"` / `appearance_states: ["SAME"]` | that character's `outfit_demand_id` / `appearance_state_demand_ids` in the previous state (a `SAME` with nothing to keep is a named error) |
| `prop k:` — holder key or `(none)`, `state_key` | props entry `prop: "@k"` | the k-th prop's `prop_demand_id` in the previous state's order |

Anything else in those three wire fields is a NEW key a demand id is minted from. `SAME` and `@k`
cannot be keys (`Identifier` is lowercase and admits no `@`), so the two vocabularies never
collide. The output contract tells the model: keep an outfit with `SAME` unless the story changes
it; an outfit change inside one scene needs a `WARDROBE_CHANGE` effect (C-M19, the season critic's
rule); cite a prop the previous state holds by its number, never by a new key.

### 2.5 The translation prompt and the episode-critic prompt

**The translation.** Line 1 `[call: story_v3.translation]`. Task: for each line of the architect's
stored output, write the Simplified-Chinese text and check the English (correct it where it is
wrong). Inputs: the trusted `episode number: {{episode_number}}` line; `{{title_en}}`;
`{{lines}}` — `line N:` sections whose first value line is the `line_id`, then the Thai and the
English text; `{{previous_findings}}`. Output: `{"lines": [{"line_id", "text_zh", "text_en"}]}`.

**The critic.** Line 1 `[call: story_v3.episode_critic]`. Task: critique a CANDIDATE episode for
what the deterministic rules cannot see — (a) behaviour against the bible's psychology by story
state and drift exclusions, (b) the recap's faithfulness to the previous episode, (c) escalation
against the season plan. Inputs: the trusted episode-number line; `{{season_plan}}` (promise,
escalation shape, ending); `{{cast}}` (each bible character's key, tier, psychology by story state,
drift exclusions); `{{previous_state}}`; `{{candidate}}` — the merged episode as
`episode_text(architect_output, translation_output)` renders it: scenes with their time, place,
cast, wardrobe and props; each beat's text, hold, reveals and effects; each line's Thai, English and
Chinese text with its speaker and emotion; the recap, the CTA, the psychology entries, the promise,
the payoff debts and the escalation. Output: `{"findings": [{"severity", "rule_id", "target",
"evidence"}]}` — the bible critic's shape (no verdict field: the findings decide).

### 2.6 Registration and the pin resolvers

`register_b4_prompts(db)` — one short own transaction (B1 §8 row 4: unguarded), `owner_package="B4"`
for every version of the three prompts. Idempotent: a second call conflicts nothing (the registry's
full-row byte-compare). Called at build in **every composition that can reach a B4 pin resolver** —
the three call sites of `register_b3_prompts(db)`, by grep at base: `S/pipeline/world.py:644`,
`S/api/compose.py:137` (under the `_NullDb` guard) and `S/pipeline/production.py:561` (after the
qualification gate). The brief says "both compositions"; there are three (the B3 fix round's
BLOCKING finding 1) — the production app registers the LOCK handler whose bible continuation pins
B4's prompts, so it registers them too. The replacement binding lands only where B3's do (§10).

Pin resolvers, each resolving the CURRENT registered version so an unregistered composition fails
loudly: `architect_prompt_ref(tx)`, `translation_prompt_ref(tx)`, `episode_critic_prompt_ref(tx)`.
Every handler resolves the step input's **pinned** version — never the code's current constant
(lesson L7).

**As built (P1).** `B4_PROMPT_IDS = ("story_v3.architect", "story_v3.translation",
"story_v3.episode_critic")`; `register_b4_prompts` registers EVERY version of each in one
transaction; the three resolvers are `architect_prompt_ref(tx)`, `translation_prompt_ref(tx)` and
`episode_critic_prompt_ref(tx)`, each `_pin`ning the code's current version through
`resolve_prompt` (so an unregistered composition raises `NotFound` at the enqueue, never enqueues
an unpinned job). The mocks' trusted lines and the dispatch live in `S/pipeline/mocks.py`'s B4
block (§4).

---

## 3. The pack assembly and the continuity state (pure) — `S/story_v3/episode_assembly.py`

### 3.1 The architect's wire shape, field by field

One output: `{"episode": {...}}`. The model supplies CONTENT BY KEY; the handler stamps the rest.

```
episode.title_th, title_en          ShortText
episode.synopsis                    LongText
episode.recap                       [ {beat_id, line_ids[]} ] — [] for episode 1, at least one entry after
episode.scenes[]                    at least one:
  scene_id, story_day (>= 1), local_time ("HH:MM"), setting
  location_key                      a bible location key
  light_state                       an identifier (the planner's: e.g. morning, night-neon)
  visible_cast[]                    {character_key, framing: RECOGNISABLE | BACKGROUND}
  props[]                           {prop: "@k" | <new prop key>, holder_character_key | null, state_key}
  wardrobe[]                        {character_key, outfit: "SAME" | <new outfit key>,
                                      appearance_states: ["SAME"] | [<new state key>, ...]}
  beats[]                           at least one:
    beat_id, text, planned_hold_ms (> 0), line_ids[], reveals[] (secret ids),
    effects[]                       {effect: WARDROBE_CHANGE, subject_character_key, outfit: "SAME" | <new key>}
                                     | {effect: PAYOFF_SETTLEMENT, debt_id, resolving_action}
episode.cliffhanger_beat_id         a beat of the last scene (B1's rule)
episode.lines[]                     at least one:
  line_id, beat_id, speaker_key, off_screen, text_th, text_en,
  emotion (NEUTRAL | HAPPY | SAD | ANGRY | FEARFUL | SURPRISED),
  delivery_note (optional, <= 200), critical_terms[] (optional; the V1 {kind, value_th, value_en?})
episode.cta                         {intent_line}
episode.psychology[]                {character_key, start_state, end_state}
episode.promise, payoff_debt[] (prose), escalation
```

`timezone` is stamped `Asia/Bangkok` (the model's default). `emotion`, `framing` and `effect` are
plain strings in the FROZEN schema (B3's tier precedent): a wrong value reaches the handler and is
refused by a NAMED error, never by an anonymous `INVALID_OUTPUT`.

### 3.2 What the handler stamps — and what it refuses

| Stamped | From |
|---|---|
| `lock_authority` | the step input |
| `record_id`, `planning_scope_id`, `version` (current + 1, under the held lock), timestamps, `content_sha256` | the scope, the completion |
| `episode_number` | the step input |
| every demand id | `S/story_v3/demands.py` — the one minter: CHARACTER/EXTRAS_ROLE/LOCATION/PROP by key, OUTFIT `<character>:<outfit>`, APPEARANCE_STATE `<character>:<state>` |
| every `estimated_ms` | `estimate_line_ms(text_th)` per line; the CTA `estimate_line_ms(intent_line)`; the recap the Σ of its lines' estimates and its beats' holds **read from the predecessor pack** |
| `recap_source` | the predecessor pack's identity triple — the version the previous state names |
| `duration_target_ms` | 120_000 |
| `estimated_runtime_ms` | the deterministic sum |

**The cast index** is built once per job from the bible at `payload.bible_version`:
`{key → (kind, demand id)}` over `characters[]` (CHARACTER) and `extras_roles[]` (EXTRAS_ROLE), and
`{location key → id}`, `{secret id}`, `{debt id}`. A key declared twice — two extras roles, or an
extras role under a character's key — makes the index AMBIGUOUS and the read phase refuses it BEFORE
any model call (`Conflict`, naming the key): B4 never resolves a key by position (lessons L14, L19,
L23). The same refusal covers a persisted bible B3's own `BIBLE_CAST_KEY_COLLISION` would have
blocked; the handler assumes no critic ran.

**Named errors** (`EpisodeOutputInvalid`, one line each, B3's `named_error` shape): an unknown
field anywhere in the wire (never dropped — lesson L15); a cast key that is neither a bible
character nor a bible extras role (speakers, visible cast, wardrobe, prop holders, psychology
subjects, effect subjects); a location, secret or debt key the bible does not hold; a duplicate
`scene_id`, `beat_id` or `line_id`; a `SAME` or `@k` with nothing to keep; a psychology entry for an
extras role; a line the architect's own `beats[].line_ids` and `lines[]` disagree on (B1's rule,
restated); and every pydantic error B1's model raises when the candidate is sealed
(`episode.scenes[0].wardrobe[1].appearance_state_demand_ids: List should have at least 1 item`).
A candidate that fails the model never reaches the critic — the named error IS that attempt's
finding.

**Keys the handler admits that the critic re-checks.** A speaker key must be in the cast index
(above). The critic's known-speaker rule is the spec's three disjuncts over demand IDS — a bible
profile, a bible extras role, **or an extras-role id already seen** — and the third is reachable
only through a pack the handler did not assemble (the persisted states carry ids, not keys, so the
handler's index is the bible's): §6 states it and P3 proves it on a hand-built pack.

**The translation's coverage.** The translation output must name EVERY line of the architect's
stored output — the same count is not enough: its `line_id` set must equal the architect's (a
missing line, an unknown id or a duplicate is a named error naming the ids).

**As built (P2) — how the wire is read, and what else it refuses by name.**

- **The shape is checked against the call's own FROZEN schema** (`json.loads(ARCHITECT_SCHEMA_TEXT)`,
  the translation's likewise): a walk over the validator's vocabulary (`type`, `required`,
  `properties`, `items`, `minimum`, `minItems`, `additionalProperties: false`) names every violation
  by its path — an unknown field is `episode.<path>: an unknown field — refused, never dropped`, at
  any depth, on both sides. What the schema leaves a plain string (an emotion, a framing, an effect
  kind) is refused further on, by name.
- **Effects are typed by kind** (the frozen schema, whose validator has no `oneOf`, admits either
  kind's fields on any effect): `WARDROBE_CHANGE` carries `subject_character_key` and `outfit`,
  `PAYOFF_SETTLEMENT` `debt_id` and `resolving_action`; the other kind's field is an unknown field,
  an unknown kind is named, and a missing field of the kind is named.
- **One path vocabulary.** The assembly's own errors and B1's model errors (the candidate seal's)
  read alike — keys joined by dots, indexes in brackets: `episode.scenes[0].visible_cast[0].framing:
  Input should be 'RECOGNISABLE' or 'BACKGROUND'`. (B3's `named_error` prints pydantic's integer
  locations with dots; the assembly has its own `_named`.)
- **Named before the model's own refusal**, so a repair prompt can act on each: a duplicate
  `scene_id`, `beat_id` or `line_id` (`'scene-1' is declared twice`); a duplicate visible-cast,
  wardrobe or psychology entry in one place; a line no beat names, a line whose `beat_id` is not
  the beat that names it, a beat naming a line the output does not hold; a prop reference that is
  neither `@k` in range nor a new key (`'@2' is neither '@k' — the k-th prop of the previous state
  — nor a new prop key`); a `SAME` with nothing to keep (`'SAME' has nothing to keep — the previous
  state gives 'foil' no outfit`); a cast key that is not the bible's (`'stranger' is not a cast key
  of the season bible (a character or an extras role)`), likewise a location, a secret, a payoff
  debt; an extras role as a psychology subject; the cliffhanger outside the last scene; the runtime
  outside the band (`episode.estimated_runtime_ms: 104999 outside the 105-135 s band`). The CTA's
  and the recap's limits are the model's own lines (`episode.cta.estimated_ms: Input should be
  less than or equal to 5000`).
- **A psychology entry for a character that does not appear is refused** (`'aunt' does not appear
  in the episode …`): C-M13a's entries are the APPEARING principal and supporting characters', and
  an entry for an unseen character would move its end psychology off stage (a field §3.3 reads).
  "Appears" = a visible-cast entry, a wardrobe entry or a spoken line.
- **The two sides.** Every check on the architect's output runs first — the shape, then the keys,
  ids and links; only when none is named does the translation's output run: its shape against its
  own frozen schema, its coverage (`the translation does not cover every line of the architect's
  output; missing: line-4`; `… names line ids the architect did not write: line-999`; an id
  translated twice) and its two texts (1–1000 characters). So `EpisodeOutputInvalid.side` is
  `architect` for all of the former and `translation` for all of the latter, and a wire broken on
  both sides reads as the architect's (§8: one new content attempt repairs both).
- **`appearance_states` may mix `"SAME"` and new keys**: `SAME` expands in place to the
  character's previous states, and an id is kept once.

### 3.3 The continuity state — `derive_continuity(previous, pack)`

Pure. Takes the real previous state (`InitialContinuity` for episode 1, `ContinuityStateV3(n−1)`
after), the sealed candidate pack and the bible; returns the `ContinuityStateFields` content. The
completion seals it as `ContinuityStateV3` with `source_pack_version`/`source_pack_sha256` = the
pack just written (PB-9). **The wire carries no continuity**: no model can write a state
inconsistent with its own pack.

Order of the pack's events: scenes in order; inside a scene, its wardrobe entries, then its beats
in order (each beat's reveals, then the lines the beat names, in the beat's `line_ids` order).

| Field | Rule |
|---|---|
| `episode_number` | the pack's |
| `characters[]` | start from `previous.characters` in their order. A character that appears in a scene — a visible-cast entry, a wardrobe entry or the speaker of one of its lines — takes, from its LAST wardrobe entry in the pack (else keeps the previous ones): `outfit_demand_id`, `appearance_state_demand_ids`, and `location_demand_id` = that scene's location. `known_secret_ids`: the previous ones plus every secret a beat `reveals[]` of a scene the character APPEARS in names (a character that only wears a wardrobe entry but never appears on stage learns nothing). `end_psychology`: the character's LAST psychology entry's `end_state`; else its previous one; else, for a character with no entry and no previous state, the fixed literal `no psychology entry` (an extras role needs none; a principal or supporting character without one is the critic's MAJOR rule 13). A character new to the state is appended in first-appearance order (scene, then visible-cast order, then line order) |
| `props[]` | `previous.props` in order; each props entry in the pack sets that prop's `holder_character_demand_id` and `state_key`; a prop new to the state is appended in first-appearance order |
| `story_clock` | the LAST scene's `story_time` |
| `wardrobe_history[]` | the previous history plus one `(story_day, character, outfit)` per wardrobe entry of the pack, in scene order — a triple already present is not repeated |

Each rule has a mutation-sensitivity test: each changed input flips its own field and no other
(P2).

**As built (P2).** `derive_continuity(previous, pack)` — the `bible` argument the v0.1–v0.3
signature carried is not read: every rule is a function of the real previous state and the sealed
pack alone (the cast index already refused every key the bible does not hold). Three readings the
table leaves open, as built:

- *location* — "that scene's location" is the scene of the character's LAST WARDROBE ENTRY: the last
  scene it is seen in. An off-stage speaker later than that (a line with `off_screen`, no
  visible-cast entry) does not move a character. (The brief's default said "the location of its
  last scene"; the on-stage reading is the conservative one, and the one the v0.1 sentence names.)
- *first-appearance order* within a scene — visible-cast entries in order, then wardrobe entries,
  then speakers in line order (an off-stage line counts).
- *known secrets* — a character "appears" in a scene for this rule when it has a visible-cast entry
  or speaks a line there (off-screen included); a character only dressed in the scene (a wardrobe
  entry, never shown, never heard) learns nothing.

Helpers beside it: `continuity_fields(record)` — the continuity CONTENT of a persisted
`ContinuityStateV3` (its envelope and PB-9 pins dropped) as the plain fields the next episode
takes; `chain_continuity(previous, packs)` — the fold, what a closure revalidation re-derives from
a bound set; `continuity_record(fields, *, pack, version, now)` — `ContinuityStateV3` sealed with
`source_pack_version` / `source_pack_sha256` = the pack just written.

### 3.4 The read phase (own readonly transaction)

`load_plan_job_inputs(tx, store, payload) -> PlanJobInputs`, in this order, each refusal a named
error raised before any model call:

1. **The three pins**, each resolved by its PINNED version (§2.6).
2. **The intake** — hash-pinned, as B2's and B3's handlers (`bible.py:210-227`'s first step).
3. **The approved proposal by LOCK hash and the approval event** — B3's `approved_proposal` and
   `require_lock_approval`, imported (`bible.py:161`, `:190`), never copied. **N =
   `proposal.episode_count`.**
4. **The bible at `payload.bible_version`** — `store.read(…, version=payload.bible_version)`; a
   version that does not resolve is `NotFound`. The cast index (§3.2) is built here.
5. **The seam** at the version the bible completion that wrote that bible version also wrote: the
   scope's SUCCEEDED `story_v3.bible` job whose `Succeeded.result.version` equals
   `payload.bible_version` names it in `result.seam_version` (B3 note §4.5). Not found is
   `Conflict` — the seam is never read "current", which a later bible revision could move under an
   in-flight repair (fact 18).
6. **The previous state.** Episode 1: the bible's `initial_continuity` (C-N1). n > 1: the current
   `ContinuityStateV3` at `continuity:<scope>:<n−1>` — `NotFound` when none exists (episodes are
   planned in order; a skipped episode is never planned).
7. **The predecessor pack** at the version that state names — `store.read` at
   `source_pack_version`, its `content_sha256` compared to `source_pack_sha256` — and the rule
   fact 14 states: the CURRENT pack n−1 must be that same version; a state that names a superseded
   pack is `Conflict("the previous state was not produced by the current predecessor pack")`, never
   guessed (P2: fact 14's same-version rule refused by a named error when broken).

Within one round the previous state and the predecessor pack are stable while episode n is planned
— the chain is serial and no later round re-plans n−1 while n's job of the same round is live — so
the same `logical_call_id` always re-freezes the same bytes.

**As built (P2).** `load_plan_job_inputs(tx, store, payload) -> PlanJobInputs` carries
`episode_number` as a FIELD (the seed is already stamped episode 1, so it cannot be read off
`previous.episode_number + 1`), `intake`, `proposal`, `lock_authority`, `bible`, `seam`, `previous`,
`predecessor`, `index` and `prompts` — `PlanPrompts`, the architect's, the translation's and the
critic's canonical texts, resolved by `resolve_plan_prompts(tx, payload)`: each pin by its PINNED
version; a missing pin, or one naming another call's prompt, is `SchemaInvalid`; a tampered hash
`Conflict`; an unregistered version `NotFound`. Steps 2 and 3 are B3's own loader, reused, not
copied: `bible.load_bible_job_inputs(tx, store, payload)` reads only `intake_ref`, `season_id` and
`lock_authority`, which `PlanEpisodeStepInput` carries unchanged. Inside step 3: an episode past N
is `Conflict` (`episode 21 is outside the approved episode count 20 (the LOCK authority)`). Step 5
is `seam_for_bible_version(tx, store, season_id, bible_version)`: the scope's SUCCEEDED
`story_v3.bible` job whose `outcome.result.version` equals the pinned bible version names
`outcome.result.seam_version`; none, or two different ones, is `Conflict` (`no bible completion
wrote bible version …; the seam is never read as current`). Step 6's missing state is `NotFound`
(`no continuity state for episode n-1; episodes are planned in order`); a state filed under episode
n−1 whose content names another episode is `Conflict`. Step 7's refusals: the pack at the named
version missing — `NotFound`; its hash not `source_pack_sha256` — `Conflict`; the CURRENT pack n−1
not the named version — `Conflict("the previous state was not produced by the current predecessor
pack")`.

---

## 4. The mock outputs and the lane's dispatch — `S/pipeline/mocks.py`

Pure functions of the frozen request (B2's fix-2 way 1). `_DISPATCH` (`:490-494`) gains
`ARCHITECT_CALL_MARKER`, `TRANSLATION_CALL_MARKER` and `EPISODE_CRITIC_CALL_MARKER`; a prompt
without a marker still gets `mock_proposal_output` exactly as before.

### 4.1 `mock_architect_output(request_text)` — the arithmetic, pinned

Everything it reads is either a trusted template line or a structured value line, each sanitized
before use (B3's `_unique_keys`, `:324`): the trusted `episode number: N`, `season episode count:
N` and `this episode has a recap: true|false` lines; the bible block's `cast brief N:` first value
line (the key) and its `> tier:` line, the `extras role N:` keys, the first location key; the
previous state's story day and each character's key and end psychology; the previous episode's
first two beats and their first line ids. Fixed fallbacks (`lead`, `foil`, `ally`, `market-row`)
when the prompt carries none.

| Piece | Value |
|---|---|
| scenes | **3**, all at the bible's first location; beats **4 + 4 + 3 = 11** |
| cast | scene 1 and scene 3: characters 1 and 2 visible (`RECOGNISABLE`); scene 2: characters 1 and 3; the bible's first extras role `BACKGROUND` in scene 1 when one is declared |
| speakers | the scene's two visible bible characters alternate, 4 lines a beat — **44 lines**, at most 2 per beat, 3 distinct in the episode |
| `text_th` | fixed Thai phrases of exactly 5 code points (`ไปไหน`, `ใครวะ`, `เอาน่า`) — `estimate_line_ms` gives **2_300 ms** each: 44 × 2_300 = **101_200** |
| `planned_hold_ms` | **1_200** a beat: 11 × 1_200 = **13_200** |
| `cta.intent_line` | `ตามตอนต่อไป` (11 code points) — **4_100 ms** |
| recap (n > 1) | the previous episode's first two beats, each with its first line: 2 × (1_200 + 2_300) = **7_000** (≤ 10_000) |
| **runtime** | episode 1: 101_200 + 13_200 + 4_100 = **118_500**; n > 1: + 7_000 = **125_500** — both inside 105_000–135_000 |
| story time | episode 1: the previous state's story day; n > 1: that day + 1 — every episode on its own day, `09:30`, light state `morning` |
| wardrobe | a character whose previous-state entry keeps an outfit: `SAME` / `["SAME"]`; one with none: the new keys `everyday` / `["neutral"]` — so an outfit's demand id never changes across the season |
| props, reveals, effects | none |
| psychology | one entry per PRINCIPAL/SUPPORTING character that appears: `start_state` = that character's end psychology in the previous state (the fixed `steady` on first appearance), `end_state` a fixed text — so episode n's start is exactly episode n−1's end |
| cliffhanger | the last beat |

`test_v3_episode_prompts.py::test_the_mock_architect_runtime_lies_in_the_band` proves the band for
n = 1 and n > 1 through the real assembly; the 20- and 30-episode runs (P7) prove a whole chain of
the same function.

**As built (P1) — how a mock reads, and its fixed values.** `_section_fields` reads a section two
ways, both template-owned: (1) the section's FIRST RUN — the value lines directly after its label
line, which the render fills only with identifiers and enumerations — by `prefix: `; (2) exactly
the ONE value line after a nested TEMPLATE label line (`tier:`, `end psychology:`, `line_ids:`,
`text_en:`), taken whole. A non-prefixed line that is not a label of the section ends the first
run; a `=== ` marker ends the section; so a forged label, marker or trusted line inside a value
never moves a reading (`test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading`). The
trusted lines are matched at a line start as whole lines (`^episode number: (\d+)$`), which only
the unprefixed template substitution can produce. Fixed values: `text_th` `ไปไหม` / `ใครวะ` /
`บอกมา` (5 code points each), `text_en` `Are you going?` / `Who are you?` / `Say it.`, `title_en`
`Episode <n>: The Ledger Tightens`, the setting `The market row`, the beat text `Beat <k>: the
market row holds its breath.`; the tier fallback `["PRINCIPAL", "SUPPORTING", "SUPPORTING"]` over
the key fallback `lead` / `foil` / `ally`; a character with no previous outfit takes the NEW outfit
key `everyday` and an extras role `crowd` (so the two never share an outfit key), both with the
appearance state `neutral`; the psychology entries cover every PRINCIPAL or SUPPORTING bible
character (each appears in the mock's scenes) — `start_state` is that character's end psychology in
the previous state (the fixed `steady` on first appearance), `end_state` the fixed
`steadier: the ledger is faced, not feared`; the recap cites, per previous `beat k:` section, its
`beat_id` and the FIRST id of its `line_ids` — real beat and line ids of the pack the prompt
rendered — up to two entries, and falls back to its own numbering (`beat-1`/`line-1`,
`beat-2`/`line-5`) only when the prompt carries no previous episode at all. In the mock's own
chain that recap is 2 × (1_200 + 2_300) = 7_000; P1 proves the band at n > 1 over a predecessor
`b3_support.build_pack` seals (its one recappable beat: 6_000 + 4_000 = exactly the 10 s cap, so
the test also pins the cap from inside); P2 and P4 prove the mock's own chain through the real
assembly.

**As built (P2 — two corrections to the P1 mock, both found by P2's assembly tests).** (1) P1's
mock never wrote `SAME`: its previous-state reader stored each field's WHOLE value line
(`outfit: SAME keeps it`) and compared it with the bare text, so every character got a new outfit
key every episode and the seed's outfit was not kept into episode 1. It now reads the text after
the label's prefix (`_prefixed`). (2) The psychology entries cover only the PRINCIPAL / SUPPORTING
characters the mock's scenes SHOW (C-M13a; the assembly refuses an entry for a character that does
not appear), so the mock is handler-valid over a bible of three to six briefs, not only over the
three-brief mock bible.

### 4.2 The other two mocks

- `mock_translation_output(request_text)` — `{"lines": [...]}`: for each `line N:` section of the
  translation prompt, its `line_id` and the `text_en` it carries (unchanged), with a fixed Chinese
  text — the coverage rule's exact set.
- `mock_episode_critic_output(request_text)` — `{"findings": []}`.

### 4.3 The dispatch key

Line 1 of the frozen prompt, by equality (`mock_story_output`, `:497-505`, unchanged): by the render
rule that line is template-owned, so no untrusted value can forge it. A model may ECHO a marker;
that text lands on a `> ` line of a later prompt, where the dispatch never looks.

**As built (P1).** The three markers are module constants of `prompts_b4` (`ARCHITECT_CALL_MARKER`,
`TRANSLATION_CALL_MARKER`, `EPISODE_CRITIC_CALL_MARKER` — `[call: story_v3.architect]`,
`[call: story_v3.translation]`, `[call: story_v3.episode_critic]`); `_DISPATCH` gains their three
entries, keyed by exact equality on line 1 (no prefix reading). `mock_translation_output`
echoes each line's `text_en` unchanged (the offline translator corrects nothing) and writes a
fixed Chinese text per line from `你去吗？` / `你是谁？` / `你说吧。`. `episode_text` — the MERGED
candidate the critic prompt renders — is a pure function of the two stored outputs: the
architect's wire with every line's Chinese and checked English from the translation, every field a
value line (so the candidate's own labels are prefixed too: `> text_zh:` then `> > 你去吗？`).

---

## 5. The deterministic episode critic (§6.1) — `S/story_v3/episode_critic.py`

Pure: `critique_episode(candidate, *, previous, predecessor, bible, approved_episode_count) ->
list[EpisodeFinding]`. It takes real records, reads no database, and assumes nothing about whether
B1's validators or the handler ran (each model rule is restated so a direct call is as strict as a
handler call). **§6.2's season rules are B5's; B4 builds none.**

### 5.1 The finding shape

`EpisodeFinding` extends B3's in-memory `Finding` (`bible_critic.py:107`: severity, rule_id, target,
evidence, source; `blocks` fails closed) with `target_kind` and `target_ref` — the two parts of
`CriticTargetV3` (`pack`, `scene`, `beat`, `line`). `finding_line` (B3's, imported) renders a
finding for the repair prompt and the failure detail; `has_blocking`, `finding_summary` and the
`llm:` namespacing are B3's too. Findings are emitted in a fixed order — by rule family (the table
below), then by the pack's own order (scene, beat, line) — so the same pack always yields the same
list.

**As built (P3).** The rule ids are LOWERCASE snake_case — `episode_visible_cast_without_wardrobe`,
`episode_premature_reveal`, … — not the uppercase spelling of the table below:
`CriticFindingV3.rule_id` is an `Identifier`, and one rule is spelled the same way in a repair
prompt and in the persisted report. `RULE_ORDER` lists every id in its family's place (the table's
order); the critic sorts by that index (a stable sort, so a family keeps the pack's own order).
`report_findings(findings) -> list[CriticFindingV3]` builds what `critic:<scope>:<n>` carries — each
target as a `CriticTargetV3`, an LLM finding's rule id prefixed `llm-` (the job result's summary
namespaces it `llm:`). A finding's `target` is a PATH in the assembly's vocabulary
(`episode.scenes[0].beats[1].reveals`); its evidence names cast members by KEY and a prop the
previous state holds by its `@k` index there; a leak's evidence names the secret id, never its fact;
an unknown speaker's names the LINE, never the bare demand id (an evidence line rides a repair
prompt, and a uuid names nothing a model can act on).

### 5.2 The rule families, in emission order

| # | Rule id | Severity | The rule |
|---|---|---|---|
| 1 | `EPISODE_MODEL_INVALID` | CRITICAL | the candidate fails `EpisodePackV3` (re-stated; one finding per model error). Unreachable through the handler — its named error is the finding |
| 2 | `EPISODE_VISIBLE_CAST_WITHOUT_WARDROBE` | CRITICAL | a visible-cast entry whose scene carries no wardrobe entry for it |
| 3 | `EPISODE_UNKNOWN_SPEAKER` | CRITICAL | a line whose speaker is none of: a bible character's demand id, a bible extras role's, an extras-role id already seen (a `character_demand_id` of the previous state). C-M13b |
| 4 | `EPISODE_LINE_TEXT_MISSING` / `EPISODE_EMOTION_UNKNOWN` | CRITICAL | an empty TH/EN/ZH text; an emotion outside `V3_EMOTIONS` (the model's own rules, restated for a direct call) |
| 5 | `EPISODE_SPEAKERS_PER_BEAT` / `EPISODE_SPEAKERS_PER_EPISODE` | CRITICAL | > 2 distinct speakers in a beat; > 5 in the episode, off-screen counted (§1.6, §2.2 — restated) |
| 6 | `EPISODE_PREMATURE_REVEAL` / `EPISODE_SECRET_LEAK` | CRITICAL | a beat `reveals[]` naming a secret whose `planned_reveal_episode` > n; a secret held back past n whose normalized fact (≥ 20 characters) appears in the normalized pack text — the V2 check (`script_maker.py:540-545`), `_normalized_text` imported, the loop re-stated over the V3 pack's own `model_dump_json()` |
| 7 | `EPISODE_RUNTIME_BAND` / `EPISODE_RECAP_LIMIT` / `EPISODE_CTA_LIMIT` | CRITICAL | the runtime outside 105_000–135_000 or unequal to its deterministic sum; a recap over 10_000; a CTA over 5_000 (restated) |
| 8 | `EPISODE_TBD_LITERAL` | CRITICAL | the literal `[TBD]` in a render-required field (§5.3) |
| 9 | `EPISODE_RECAP_UNKNOWN_BEAT` / `EPISODE_RECAP_UNKNOWN_LINE` | CRITICAL | a recap entry naming a beat, or a line outside its beat, that the predecessor pack at `recap_source`'s version does not hold (OB-17); a recap on episode 1; a missing recap after it (restated) |
| 10 | `EPISODE_PROP_CONTINUITY` | MAJOR | a prop's FIRST entry in the episode contradicts the previous state's holder or state for that prop |
| 11 | `EPISODE_LIGHT_IMPLAUSIBLE` | MAJOR | a scene whose light state is implausible for its local time (§5.4) |
| 12 | `EPISODE_CLIFFHANGER_MISSING` | CRITICAL by B1's model, MAJOR by §6.1 — emitted MAJOR on a `model_construct` record that carries none | a missing cliffhanger beat |
| 13 | `EPISODE_PSYCHOLOGY_MISSING` | MAJOR | an appearing PRINCIPAL or SUPPORTING character (a bible character of that tier with a line or a visible-cast entry — C-M13a) with no psychology entry |

**Not B4's rules** (pinned so nothing is silently assumed): an unknown debt reference, the
impossible wardrobe day, debt settlement and seam status (§6.2 — the season critic's, against the
final set); whether a speaker is in the scene's visible cast (an off-stage speaker is legal);
outfit keys beyond `SAME`/new; whether a wardrobe entry names a character the scene does not show.
Rules 2 and 9's "unknown" halves are also refused at assembly for KEYS; over demand IDS only the
critic sees them.

**As built (P3).** `critique_episode(candidate, *, previous, predecessor, bible)` — the
`approved_episode_count` the v0.1 signature carried is not read: no §6.1 rule needs N.

- *Rule 1, fail closed.* B1's own validators are re-run over the candidate (`model_dump` →
  `EpisodePackV3.model_validate`; the hash-seal error dropped). A model error a rule below
  RE-STATES is that rule's, never a second finding under `episode_model_invalid`: by location —
  `cliffhanger_beat_id` → rule 12; `recap_plan` (present on episode 1, absent after) → rule 9's
  presence rules; `recap_plan.estimated_ms`, `cta.estimated_ms`, `estimated_runtime_ms` → rule 7;
  `lines[i].text_th|text_en|text_zh`, `lines[i].emotion` → rule 4 — and, for the model validator's
  own messages, by message (the two speaker caps → rule 5). Every other error (a length bound, a
  pattern, the beat link, the location cap) is one CRITICAL `episode_model_invalid` naming the
  field. And a model error whose rule found NOTHING is still reported under rule 1 — never a
  silent hole.
- *Rule 9 as built* carries three more ids: `episode_recap_on_first_episode` (a recap on episode 1),
  `episode_recap_missing` (none after it) — both CRITICAL, the model's own rules — and
  `episode_recap_source_mismatch` (CRITICAL): the predecessor record the critic was given is not
  the one `recap_source` names by identity triple (a direct caller's error; through the handler the
  read phase guarantees it). An entry naming a beat the predecessor does not hold is ONE finding —
  its lines are not reported again. With no predecessor record to read, every entry is an unknown
  beat.
- *Rule 12 as built:* a cliffhanger that names no beat of the pack is MAJOR (§6.1); one that names
  a beat of another scene is CRITICAL (B1's own rule, restated) — both under `episode_cliffhanger_missing`.
- *Rule 10* reads a prop's FIRST entry only (its later entries may change hands on the page); the
  previous state's holder and state are compared by demand id and `state_key`.
- *Rule 11* emits one finding per scene, naming each time-bearing segment that fails and the window
  it was read against; a window that wraps past midnight (`night`, `midnight`: 20–5) admits
  `hour >= 20 or hour <= 5`.
- *Rule 13* takes "appears" in first-appearance order — every scene's visible cast, then every
  line's speaker — so a character heard but never seen is covered.

The critic is PURE and lands in P3 as a module with its tests; the handler's loop that calls it is
P4's (`plan_episode.py`).

### 5.3 The render-required list

A `[TBD]` is CRITICAL in: `title_th`, `title_en`, `synopsis`; every scene's `story_time.setting`;
every beat `text`; every line's `text_th`, `text_en`, `text_zh`; `cta.intent_line`; every psychology
`start_state` and `end_state`; `promise`; every `payoff_debt[]` item; `escalation`. **Not**
render-required: a line's `delivery_note` (a direction note, empty by default — the "one elsewhere
passes" case) and `critical_terms[]`.

### 5.4 The light-state table (the spec gives none)

A light state is an open `Identifier`. It is split on `-` and `_` into segments; each segment that
names a time must be plausible for the scene's `local_time` hour; every other segment (interior and
weather states — `practicals`, `neon`, `overcast`, …) carries no time.

| Segment | Plausible local time |
|---|---|
| `night`, `midnight` | 20:00–05:59 |
| `dawn`, `sunrise`, `daybreak` | 05:00–07:59 |
| `morning` | 05:00–11:59 |
| `noon`, `midday` | 10:00–14:59 |
| `afternoon` | 12:00–17:59 |
| `dusk`, `sunset`, `twilight` | 16:00–19:59 |
| `evening` | 17:00–23:59 |
| `day`, `daylight`, `daytime` | 06:00–18:59 |

(Exact segment match, so `afternoon` is not read as `noon`.) Pending ruling.

**As built (P3).** `LIGHT_STATE_WINDOWS: dict[str, tuple[int, int]]` (start hour, end hour, both
inclusive). A light state is split on `-` and `_`; a segment outside the table is never judged.

---

## 6. The LLM episode critic — default off (O-B5, C-M14, OB-15 (b))

A new `Settings` field `v3_episode_critic: bool = False`, read by `from_env` from
`MICRODRAMA_V3_EPISODE_CRITIC` through the existing `flag()` (`S/config.py:138-142`). **Global, read
at `plan_episode` dispatch**: the composed handler reads `settings.v3_episode_critic` inside the
handler, at every claim — never frozen at composition. Off: no critic call is frozen at all. On:
one critic call per content attempt that passes the deterministic critic, over its pinned prompt —
the LLM pass never runs on a candidate the deterministic critic refused (the repair already carries
those findings; B3 note §4.4 step 4) — adding findings at any severity that never waive a
deterministic one. Its CRITICAL sends the attempt to a repair; its MAJOR and MINOR pass and ride the
persisted report. Its output is read by `llm_episode_findings(output, pack)`: B3's defensive
reader, then each finding's free-text `target` is matched against the pack's own ids — a scene id, a
beat id, a line id — and defaults to the pack (`kind="pack"`, `ref="episode"`) with the original
text kept at the head of the evidence.

**As built (P6).** `Settings.v3_episode_critic: bool = False` and, in `from_env`,
`"v3_episode_critic": flag("V3_EPISODE_CRITIC")` — the environment variable
`MICRODRAMA_V3_EPISODE_CRITIC`, refused as `flag()` refuses the others. The handler reads
`settings.v3_episode_critic` INSIDE `handler(ctx)` — the composed lane passes `world.settings`,
so the switch is global and read at every dispatch. The call: `EPISODE_CRITIC_MODEL = "opus"`
(pending ruling), `EPISODE_CRITIC_DEADLINE_S = 180`, the id `…:a<attempt>` beside the architect's
for the same content attempt. A gateway-invalid critic output (`LlmCallFailed`) is an invalid
attempt that DROPS the architect result — a critic finding is about the whole candidate, so the
next attempt is a new content attempt with new architect, translation AND critic ids (not a
translation-only repair). `llm_episode_findings(output, pack)` lives in `episode_critic.py`: the
target is matched EXACTLY against the pack's line, beat and scene ids, else the pack with
`target: <the model's text> — ` at the head of the evidence; the rule id is normalized to a slug
(lowercase, every run outside `[a-z0-9_.-]` one dash, at most 100 characters, `finding-<index>`
when nothing is left) because the persisted report prefixes it `llm-` and `CriticFindingV3.rule_id`
is an `Identifier`; the evidence is bounded at `LINE_EVIDENCE_LIMIT` (600).

---

## 7. The persisted episode critic report

`CriticReportV3` at `critic:<scope>:<n>` (`v3_story_record_id("critic", scope, str(n))`), scope
`episode`, `episode_number = n`, one version per completed planning attempt — written in the same
`save_bundle` as the pack and the continuity state. `findings` are the FINAL attempt's
non-blocking findings (the deterministic critic's MAJOR, the LLM critic's MAJOR and MINOR), each as
`CriticFindingV3(severity, rule_id, target = {kind, ref}, evidence)`; an LLM finding's `rule_id` is
prefixed `llm-` (an `Identifier` admits no colon). A clean episode persists an honest EMPTY report
(B1's fix-round rule). No persisted report ever carries a CRITICAL: a CRITICAL never completes.

---

## 8. The handler — `S/story_v3/plan_episode.py`

`build_plan_episode_handler(*, db, jobs, step, clock, tracks, settings, fault=None)` — registered
under the job type by the composition; `fault` is the test-only crash probe.

**The repair loop (C-N9): 1 initial + 2 repair rounds = 3 content attempts.** An attempt is the
architect call, the translation call, the deterministic critic and the LLM critic when on. A fresh
`logical_call_id` per content attempt and per call kind. A gateway-invalid output (`LlmCallFailed`)
and a candidate either critic refused are both invalid attempts in the same ladder; the previous
findings ride each repair prompt as value lines (B3's `history_lines`: at most 40 lines of one
earlier attempt, evidence cut at 600 characters). **After attempt 3:** `Failed(error_code=
"EPISODE_INVALID", detail=<the last attempt's notes, each prefixed "attempt 3: ">)` → the runtime
finishes the job `FAILED` in the same claim → `BLOCKED (failed)`. Success = no CRITICAL.

```
architect = None                      # the settled architect result a translation-only repair replays
for attempt in 1..3:
    if architect is None:             # a new content attempt writes a pack
        try the architect call (id …:a<attempt>)             LlmCallFailed → note, next
        try the wire's structural check (EpisodeOutputInvalid) → note, next
        architect, architect_attempt = the settled result, attempt
    try = attempt − architect_attempt + 1
    try the translation call (id …:a<architect_attempt>:t<try>)   LlmCallFailed → note, next (architect KEPT)
    try the assembly (§3)                                        refused on the translation's side → note, next (KEPT)
                                                                 refused on the architect's side → note, architect = None, next
    findings = the deterministic critic (§5)
    if no CRITICAL and the switch is on:
        try the critic call (id …:a<attempt>)                   LlmCallFailed → note, architect = None, next
        findings += the LLM critic's                            a CRITICAL → note, architect = None, next
    if no CRITICAL: complete (§8.1) and return CompletedInTransaction
    note = every blocking finding's line; architect = None; next
```

**As built (P4).** `S/story_v3/plan_episode.py` — `build_plan_episode_handler(*, db, jobs, step,
clock, tracks, settings, fault=None)`.

- *The structural check before the translation call is the assembly itself* — `assemble_episode(wire,
{"lines": []}, inputs)`. The architect's own checks run first (§3.2), so over an EMPTY translation it
raises on the translation's side exactly when the architect's side is clean: one walk of the wire serves
both, and no second validator exists.
- *Through the handler, an output that fails the call's FROZEN schema is refused at SETTLEMENT by the
  step* — `LlmCallFailed`, the outcome `INVALID_OUTPUT`: an unknown field, a missing one, a wrong type
  or a truncated document. It is a gateway-invalid output, an invalid attempt in the same ladder (the
  note `the architect call ended INVALID_OUTPUT`), and no translation is ever asked for it. The
  assembly's NAMED unknown-field error (§3.2) is the second guard, for a wire that reaches it — a
  direct call, as P2 proves. "Refused, never dropped" holds at both layers (L15).
- *The notes a failure detail carries* — each prefixed `attempt N: ` in the repair prompt and
  `attempt 3: ` in the job's `outcome.detail`: `the architect call ended <outcome>`; `the architect's
  output was refused: <errors>`; `the translation call ended <outcome>` (the architect result KEPT);
  `the output was refused: <errors>` (the assembly's, after the translation — on the architect's side
  the architect result is dropped).
- *A pack that passes the assembly but fails the critic* reaches the repair with the critic's finding
  lines (`[CRITICAL] episode_visible_cast_without_wardrobe at episode.scenes[0].visible_cast — …`).
- `tracks` and `settings` are accepted for the lane's one handler shape. `tracks` is never called —
  this completion advances nothing; `settings` is where P6's switch is read.

**The translation-only repair** (the brief's default): a translation call that fails, or a
translation output the assembly refuses, is repaired on the SAME architect result — the settled
architect call is replayed (no second model call for it) and only the translation gets a fresh id
(`t2`, then `t3`) — and consumes one of the two repair rounds. The translation prompt carries the
attempt's history; the architect prompt is not re-rendered, and a recovered handler re-renders
attempt 1's architect prompt over the same (empty) history — the same bytes (fact 18).

**"Checks EN" (the brief's default; pending ruling):** the translator may return a corrected
`text_en`; the handler adopts it and records the number of corrected lines in the job result
(`en_corrections`). The critic runs on the merged pack.

### 8.1 The completion through the D5 seam — `complete_episode` (§7.1, D5; PB5-2)

ONE transaction, in the pinned v1.4 order — **B3's profile-completion shape with the documents and
the continuation of the bible's**:

1. **#2a** `SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE` (held through the
   completion).
2. `fence(tx, FenceScope(season_id, track="planning"), expected=payload.expected_content_revision)`
   on the held row (SHARE, re-entrant). A stale result raises `StaleContentRevision` → the runtime
   finishes the job `CANCELLED (STALE_CONTENT)`; nothing is written, nothing continues.
3. **No #4** — this completion advances no planning state and opens no gate. Planning stays `BIBLE`
   from episode 1 to the last; `BIBLE → PLANNED` is B5's finalization. The tracer conformance test
   is the arbiter (P4, P5), with the bible completion as the "no #4" probe's positive control.
4. The three records sealed at current + 1, each read under the held lock: the pack at
   `episode:<scope>:<n>`, `ContinuityStateV3` at `continuity:<scope>:<n>` (PB-9's pins), the report
   at `critic:<scope>:<n>`.
5. **#5** `jobs.finish_in(tx, ctx.job.id, worker_id=ctx.worker_id, outcome=Succeeded(result),
   now=now)` — the shipped seam: FOR UPDATE first, `_check_ownership()` first. `S/core/jobs.py` and
   `S/workers/runtime.py` are not edited.
6. The documents through `StoryV3Store.save_bundle(tx, [pack, continuity, report])` — **no advisory
   lock, no document-row lock**; the L27 guard is the held #2a row (readiness (2)).
7. The read-back (plain reads): all three at their versions.
8. The join read over persisted members (plain reads — §9) → the continuation `enqueue`, when the
   join names one.
9. The L2 outbox leaf rides the events of steps 5 and 8 (every lock after the first leaf is a
   re-entrant take of a held row or an INSERT).

`CompletedInTransaction(ctx.job.id)` is returned only after the transaction committed. A handler
that cannot complete (stale fence, cancelled, lease or name lock lost, a missing pin) returns an
ordinary outcome or lets the fence's error propagate, and the runtime finishes as today. The §5.2
signals propagate untranslated — a deferred call parks the job and writes nothing.

**As built (P4).** `complete_episode(db, *, jobs, clock, store, ctx, payload, assembled, findings,
episode_count, fault=None, result_extra=None)` — `assembled` is P2's `AssembledEpisode`, `findings`
the final attempt's non-blocking ones. TWO things are read before `finish_in`, as plain reads: the
completing job's `causation_id` (its round's origin) and, from it and the step input alone,
`episode_join.fail_closed_reason(payload, cause)` — so the job's own persisted `Succeeded.result`
carries `continuation_reason`. The join's DECISION (`continue_round`) is read after the documents, as
B3's is; `continuation_job_id` rides the return value only. The read-back asserts all three documents
at their versions.

The `Succeeded.result`: `{"round", "generation_round", "episode_number", "pack_version",
"continuity_version", "critic_version", "attempts"` (the content attempt that passed, 1–3),
`"en_corrections"`, `"findings"` (B3's `finding_summary` of the final attempt's non-blocking
findings) and `"continuation_reason"` — `None`, or, on the fail-closed branch of §9, the sentence
that names why nothing continued. (It is a property of the step input alone, so the job's own
persisted result can carry it; the join's DECISION is read from the scope's jobs, as B3's is.)

### 8.2 The fault hook (PB5-2)

`complete_episode(…, fault="before-commit")` raises B2's `FaultInjected` (`propose.py:99`) as the
LAST statement inside the transaction block (test-only; production compositions never pass it).
Both LLM results are persisted and settled before the fault; recovery replays them (L10).

---

## 9. The episode-continuation join (§7.1 — B4's half of "B4/B5 add the joins") — `S/story_v3/episode_join.py`

One pure decision over persisted facts, made under the held #2a row.

**The round's identity is not `payload.round`** (fact 5). The members of a round are the scope's
`story_v3.plan_episode` jobs that share the completing job's **`causation_id`** — the round's origin
(B3's bible job for the initial round; a Revise's approval event or a season-critic job for B5's).
Every member the join enqueues **propagates that cause** (`causation_id = ctx.job.causation_id`), so
a serially produced round still shares one identity. B3's own pin (`plan(1).causation_id == the
bible job`) is untouched.

**The membership.** A step input without the carrier is the INITIAL round: members `1..N`. With the
carrier: the members are `authorized_episode_numbers`, and the round's origin is
`repair_origin`. **Fail closed (PB-4):** a job of round > 1 whose carrier is ABSENT writes its
documents, finishes the job and **enqueues nothing**; the join is not even evaluated and the result's
`continuation_reason` names it (`a plan round after the first carries no round carrier; nothing
continues outside a persisted membership (PB-4)`).

**The member ledger.** `read_member_ledger(tx, scope, cause, members, self_job_id)` reads, for each
episode of the round's set, the round's persisted jobs (same scope, type `story_v3.plan_episode`,
`causation_id` = the cause, `input->>'episode_number'` = the episode) — a replacement a Retry
created shares the cause — and folds them, most severe last:

| The episode's jobs in the round | Status |
|---|---|
| none | `NOT_ENQUEUED` |
| any SUCCEEDED (the completing job counts as SUCCEEDED) | `DONE` |
| else any FAILED or CANCELLED | `BLOCKED` |
| else (QUEUED, RETRY_WAIT, WAITING_*, RUNNING, NEEDS_RECONCILIATION …) | `PENDING` |

**The rule** — `decide_continuation(ledger, *, episode_number, repair_origin, authorized)`:

| Ledger | Decision |
|---|---|
| every member `DONE` | **the terminal continuation** |
| any member `PENDING` or `BLOCKED` | **nothing** (a failed or cancelled sibling never satisfies the join) |
| otherwise (the rest `DONE` or `NOT_ENQUEUED`) | **enqueue the lowest member not yet enqueued** — a serial producer gets its next member; a fan-out producer, whose members all exist already, never reaches this row with a `NOT_ENQUEUEUED` member |

**The next member**: `plan_episode(m)` at the completing job's `round`-independent fields — the
same `lock_authority`, `bible_version`, `intake_ref` and `generation_round`, `expected_content_revision`
= the held row's, the same carrier (so a serial scoped round stays scoped), the three pins
resolved from the registry at the enqueue, `logical_work_id = plan:<scope>:<m>`, and `round` =
**m's own next planning round** — one past the highest `round` any `story_v3.plan_episode` job of
the scope already carries for episode m (any status), read under the held row; 1 when m has none
(B1 §6's allocation: 1 on the initial plan, k+1 on each re-plan — never the completing job's
`round`, which is the completing EPISODE's: fact 5). The semantic key follows
(`story_v3_semantic_key("story_v3.plan_episode", scope, round=<that round>, generation_round=<the
completing job's>, n=m, lock_authority=…, bible_version=…)`). **The initial round never goes past
N:** m ≤ N = the approved proposal's `episode_count`; the bound 8_999 is never approached
(readiness (7)).

**The terminal continuation** enqueues `story_v3.season_critic`: `logical_work_id =
season-critic:<scope>`; semantic key `story_v3.season_critic:<scope>:r<critic round>:g<generation
round>`; `generation_round` = the completing job's; `round` = **`next_critic_round(tx, scope)`** —
ONE named function: one past the scope's highest existing `story_v3.season_critic` round (any
status, any generation; none → 1), which B5 may replace; `repair_origin` and
`authorized_episode_numbers` = the round's own (None and empty for the initial round; PB-4: every
round persists its origin and its authorized set); the scope's real intake ref; the held row's
content revision; **unpinned** (fact 6). **Exactly one:** the enqueue is skipped when a
`story_v3.season_critic` job of the scope already carries that critic round — so two completions
that computed different generation rounds still never produce two critic jobs. `causation_id` = the
completing job's id.

**As built (P4 — the join module lands with the ledger and the rule in their final form; the round
carrier is P5's).** `S/story_v3/episode_join.py`: `PLAN_JOB_TYPE`, `SEASON_CRITIC_JOB_TYPE`,
`MemberStatus`, `member_status` (the fold), `read_member_ledger`, `Continuation`, `decide_continuation`,
`initial_members`, `fail_closed_reason`, `next_plan_round`, `next_critic_round`, `continue_round`.

- *P4's membership is the initial round's* `1..N` (`initial_members(episode_count)`, read under the
  held row). Every member of a serially produced round shares one `causation_id` — B3's bible job —
  because each continuation propagates the completing job's cause.
- *The rule as coded* — `decide_continuation(ledger) -> Continuation(kind, episode_number)`: every
  member `DONE` → `terminal`; any `PENDING` or `BLOCKED` → `none`; else the lowest `NOT_ENQUEUED` →
  `member`; and an EMPTY membership never goes terminal (the vacuous "every member done" is refused).
- *Fail closed has TWO reasons*, both decided before the finish and carried in the job's own result:
  `NO_CARRIER_REASON` — a plan round after the first carries no round carrier (in P4 EVERY later round:
  the carrier itself is P5's); and `NO_CAUSE_REASON` — a job with no `causation_id` names no round whose
  members could be read (only a hand-enqueued job: every production enqueue carries one). In both the
  documents are written and the job finishes; nothing is enqueued.
- *The terminal enqueue* returns the critic job the scope already carries at that critic round, so a
  second completion that reaches the terminal row enqueues nothing and still names the job.
- `next_critic_round` and `next_plan_round` are built here in their final form (P5 proves the former on
  a later round; B5 may replace it).

**As built (P5 — the carrier).** `round_members(payload, episode_count)`: the carrier's authorized set, ASCENDING, when the job carries one; else the initial round's `1..N`. `fail_closed_reason` names `NO_CARRIER_REASON` for a LATER round (`round` > 1) without its carrier and `NO_CAUSE_REASON` for a job with no causation id — both decided before the finish and carried in the job's own result, the documents written. The next member a scoped round enqueues carries the SAME carrier (`repair_origin` and the whole set) and the same cause, so a serial scoped round stays scoped and never leaves its set; the terminal `story_v3.season_critic` job carries the round's own origin and authorized set (neither for the initial round). `next_critic_round` is proved on later rounds: one past the scope's highest existing critic round whatever its status — a third round names critic round 3 while rounds 1 and 2 are still QUEUED. A round-1 job that carried a carrier (no flow produces one) would be read by its carrier's set, the persisted membership.

**B5 owns every producer of a later round** (a Revise's noted packs, a repair round's re-plans) and
their tests. B4 proves the join itself by enqueueing a two-member round the way B5 will (P5) and
names the seam points in the report.

---

## 10. The replacement retry (PB-2) and composition

**The replacement** — `enqueue_plan_replacement(tx, *, db, jobs, season_id, failed_job_id) ->
EnqueueResult`, B3's shape (`bible.py:839-907`) on the caller's transaction inside `retry_failed`:
#2a the scope track FOR UPDATE → re-read the failed job (the right type, `FAILED`, the scope's) →
**idempotent per (failed job, current content revision)** (a replacement already stamped with the
current revision replays, `created=False`; a double-click creates one) → `generations.ensure` →
`generations.advance` (the terminal-retry advance point, B1 §2.4) → the frozen intake re-read
(hash-verified) → `enqueue`: a fresh semantic key (`g<advanced>`), an **unchanged
`logical_work_id`**, `replaces_job_id`, the same round, carrier, LOCK authority, bible version and
**pins**, the fence re-stamped at the current `content_revision`, and the failed job's
`causation_id` preserved — so the replacement is a member of the same round. A fresh generation
identity gives fresh `logical_call_id`s: the failed generation's stored output is never replayed.
`bind_plan_replacement(db, jobs)` wires the operator's existing Retry (`JobService.retry_failed` —
**no new route**) to it. **No edit to `S/core/jobs.py`.**

**Composition (where B4 has shipped).**

- `S/pipeline/handlers.py` — the story lane registers `story_v3.plan_episode` over the composed
  `story_step` (the V3 fence as its `admission`, B2's F10) and exposes its `.gateway`; `_DISPATCH`'s
  three entries.
- `S/pipeline/world.py` — `world.runtime`'s `v3_job_types` declares the four types its own handler
  set serves (`story_v3.season_critic` alone stays undeclared — A3's AT-8/D7 check);
  `register_b4_prompts(db)` beside `register_b3_prompts(db)` (`:644`); `bind_plan_replacement(db,
  jobs)` beside B3's (`:653-655`).
- `S/api/compose.py` — the registration under the `_NullDb` guard (`:137`) and the binding beside
  B3's (`:145-147`).
- `S/pipeline/production.py` — `register_b4_prompts(db)` after the qualification gate, beside B3's
  (`:561`). No story handler and no binding there, as for B3: the production world declares no
  story handler, so no `plan_episode` job can exist in it (recorded in the report).
- **B4 adds no route, no command, no UI** (§9 has no B4 row).

---

## 11. The B-T5 DB-role mechanism (C-M16, OB-16 (a))

**No statement capture.** No driver wrapper, no SQL collection. The oracle is two facts: the run
succeeds under the role, and the role provably cannot read the forbidden tables.

**The role.** A per-session LOGIN role `md_plan_<pid>_<hex6>` (`NOSUPERUSER NOCREATEDB
NOCREATEROLE NOINHERIT`), created by a fixture over the superuser connection and dropped with it —
the `runtime_login` shape (`X/conftest.py:128-140`). **No migration creates it**; no `M/` file names
it. The fixtures (`planning_login`, session-scoped; `planning_dsn`, function-scoped) live in
`X/integration/v3/test_b_t5_planning_role.py` — no shared-conftest edit.

**The privileges, per test database** (granted by `planning_dsn` over the superuser connection to
THIS test's database, which the role does not own): `GRANT USAGE ON SCHEMA public`; `GRANT SELECT,
INSERT, UPDATE ON ALL TABLES IN SCHEMA public`; `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA
public`; then **`REVOKE ALL` on exactly the seven**. No DELETE, no TRUNCATE. A test pins the revoked
set to exactly those seven — by reading the role's table privileges from the catalog
(`has_table_privilege` over every table of `public`): the role holds no privilege on the seven and
its `SELECT, INSERT, UPDATE` on every other table.

**Which connections.** ONE `Database` opened on the role's DSN feeds the whole composed planning
world — `build_pipeline_world(settings, Database(planning_dsn))`: intake → propose → LOCK Approve →
bible → `plan_episode(1..N)` → the `story_v3.season_critic` job, the `LlmStep` rows, the
completions and the joins. Every service in it shares that pool. The superuser (fixture) connection
does exactly four things: create the role and the grants, assert emptiness, run the negative and
positive controls, and — in the probe's twin — nothing else. It never does planning work.

**The exact forbidden tables** (B-T5): `assets`, `asset_lineage`, `voices`, `identity_locks`,
`identity_lock_assets`, `reference_versions`, `v2_contract_documents` (wardrobe assignments are its
`SceneWardrobeAssignment` rows).

**The negative controls.** For each of the seven: `has_table_privilege` is false for SELECT, INSERT,
UPDATE and DELETE; an actual `SELECT … LIMIT 1` on a connection logged in as the role raises
`InsufficientPrivilege` (SQLSTATE 42501). **The positive controls:** the same statement succeeds on
the fixture connection (the table exists); the role reads a table planning needs (`jobs`); the role
INSERTs and UPDATEs (`v3_story_documents` is written by the run itself). **The guard that no view or
function exposes a forbidden table to the role:** every view of `public` (`pg_views`) has a
definition that names none of the seven, and every `SECURITY DEFINER` function of `public`
(`pg_proc.prosecdef`) has a body (`pg_get_functiondef`) that names none — both re-derived from the
catalog, never assumed (at base: one view, `track_waits` over `jobs`; one function,
`md_apply_cap_amendment` over budget tables).

**The probe.** One `plan_episode` job is served by a test-only wrapper that first issues, on the
job's own connection, `SELECT 1 FROM assets LIMIT 1`, then calls the real handler: the privilege
error **fails the job** (`Failed`, `BLOCKED (failed)`), nothing is written and nothing continues —
the oracle detects a forbidden read. **And a source scan:** no module under `S/story_v3/` names one
of the seven in SQL (`FROM|JOIN|INTO|UPDATE` followed by the table name).

**The runs.** **20 episodes and 30 episodes** — the band's ends — each planned end to end through
the composed staging worker (`build_handlers(world)`, `world.runtime(handlers)`) under the role with
no scripting, the switch at its default. Complete = for every n: a current `EpisodePackV3`, the
`ContinuityStateV3(n)` it produced, and an episode `CriticReportV3` with no CRITICAL; then exactly
one `story_v3.season_critic` job, QUEUED. **The seven tables are asserted empty through the fixture
connection, before and after each run.** Each run stays under about 10 minutes under the quota; the
faster drive the note would pin (the real `JobService.claim`, the real handler, the real step and
the real completion, a tighter poll) is not needed if the first measurement fits — the measured
durations go in the report.

**As built (P7 — a test-only package: no production code changes).** `X/integration/v3/test_b_t5_planning_role.py`
(15 cases) holds the four fixtures: `planning_login` (session-scoped; `md_plan_<pid>_<hex6>`,
`CREATE ROLE … LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT` over the superuser connection,
dropped with it), `planning_dsn` (function-scoped; the grants over the superuser connection, then
`REVOKE ALL PRIVILEGES ON TABLE public.<t> FROM <role>` for each of the seven), `planning_db` (ONE
`Database` opened on the role's DSN) and `planning_world` (`build_pipeline_world(offline_settings,
planning_db)`). No shared-conftest edit.

- *What the superuser (fixture) connection does in the tests:* the fixture's role and grants; the
  emptiness assertions; the controls; the completeness READS. The season drive itself runs every read
  and write — the LOCK Approve's command inputs included — on the PLANNING pool.
- *The probe:* a wrapper closing over the real composed handler; it issues its statement on the
  planning pool in a readonly transaction BEFORE calling the handler. Under the role
  `SELECT 1 FROM assets LIMIT 1` fails the job (`permission denied for table assets`; `BLOCKED
  (failed)`; nothing written, nothing continued). Its positive control is the SAME wrapper over
  `SELECT 1 FROM jobs LIMIT 1`, which completes the episode.
- *The source scan's ONE pinned hit:* `S/story_v3/reader.py` — B1's compatibility READER
  (`read_episode_story`), whose legacy arm reads `v2_contract_documents` for a V1/V2 season. No module
  under `S/` imports it (asserted); the scan pins exactly that hit, so an offender can neither appear
  elsewhere nor grow. The brief's literal "no module under `S/story_v3/` names one of the seven" is
  therefore false at base by exactly this reader; its subject — the V3 WRITER — holds (recorded in the
  report's Deviations and Findings).
- *The runs:* unscripted, through `build_handlers(world)` and `world.runtime(handlers)` — the intake
  command, the proposal, the real LOCK Approve (the decision transaction), the bible's two calls and
  every episode's two, to the `story_v3.season_critic` job. Measured under the 45 % quota: 20 episodes
  about 17 s, 30 about 26 s — the faster drive is not needed.
- *Non-vacuity:* this package can have no red on the base (nothing in production changes), so the file
  carries a knob the gates never set — `B4_T5_MUTATION=no-revoke` skips the REVOKE: the revoked-set pin,
  the seven negative controls and the probe go red (9 failed, 6 passed), which is what proves they detect
  a missing boundary.
- *Also pinned:* the migration tail (0080–0083, B1's four) inside the role test; the schema's one view
  (`track_waits`) and one `SECURITY DEFINER` function
  (`md_apply_cap_amendment(uuid,uuid,bigint,bigint,jsonb,jsonb,uuid,uuid,text,text,uuid)`), neither
  naming a forbidden table.

---

## 12. The P0.5 and P0.6 fix sites (the brief's five and three, each red-then-green)

| # | Site at base | The fix | The red |
|---|---|---|---|
| P0.5-1 | `S/llm/step.py:878-899` (`_replays_in_flight`, the seam condition `:898-899`) | A begin that replays an operation this `ensure` will only OBSERVE skips the seam: `SUBMITTED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `UNKNOWN`. The seam still runs before every begin or rearm that STARTS an operation — none (`NOT_FOUND`), `REFUSED_PRELAUNCH` (both rearm) and **`PENDING_SUBMIT`** (the brief's "every state but the two that rearm" leaves this one out: it is neither a rearm nor observation — `_submit` starts the provider operation, so it is fenced). The contract comment (`:737-748`) is updated | attempt 1 settled, attempt 2 in flight, the content revision moves: today the job is `CANCELLED` with attempt 2 `SUBMITTED`; green: attempt 2's operation is `SUCCEEDED` and the job `CANCELLED STALE_CONTENT`, nothing written |
| P0.5-2 | `S/story_v3/propose.py:149-162` (`_SLOT_NUMBER`, `_substance`) | `_substance` KEEPS the digits. Two bodies that differ only in digit runs are one story indexed twice only when the differing runs are a SLOT INDEX: every differing run in one body is the same value, the other body's the same other value, the two distinct ordinals 1–3 (Thai digits by value); anything else (`0`/`10`, `3`/`30`, `1997`/`2003`) is distinct | the meaning twins are refused today |
| P0.5-3 | `S/story_v3/propose.py:155-162`, `:214-223` | A standalone Roman-numeral token (`I`, `II`, `III`, any case) is slot decoration: it is folded into the digit-run comparison as the value 1, 2, 3 before the letter label is removed (so `Proposal I`/`Proposal II` is a slot index, and the pronoun `I`, common to both bodies, changes nothing) | `Proposal I` and `Proposal II` land today |
| P0.5-4 | `S/story_v3/lock_gate.py:311-329` (`build_b2_decision_service`) | A B2 subclass of `V3DecisionService` — `B2DecisionService` — whose `decide` refuses EXACT duplicate `note_key`s with `SchemaInvalid` naming them, then delegates. It sits before `record_v3_decision` (`v3_gates.py:468`) — a check in `_revise` would run at step 8, after the notes INSERT at step 7. Keys that differ and only normalise alike stay allowed | the decision fails on the database constraint today (as `DuplicateSemanticKey`, the constraint translated) |
| P0.5-5 | `S/pipeline/mocks.py:219-233` (`_requested_episode_count`) | The count is read from the template's own tail — the count line, `=== END INTAKE ===`, the blank line, the REVISION NOTES header — matched as ONE unit (a `re.escape`d pattern over the four lines `prompts_b2.py:74-77` render) that must occur **exactly once**; otherwise there is no count and the default applies, so C-M15 fails loudly when the selected count differs | 20 selected and the marker in the idea → three 24-episode proposals and LOCK closed today. *(As built, P0.5:)* the red run found a second hole in the same reader — an idea opening with a newline put a forged count line at a line start ahead of a forged END marker, and the base read the FORGED count (20 against a selected 24); the one-unit read closes both: two units are never guessed between |
| P0.6-1 | `S/pipeline/world.py:393-412` (`_build_llm_reconciler`), `handlers.py:705-715` | The reconciler's provenance is the gateway's, not a constant: `handlers.story_gateway_provenance(gateway)` — the offline auto-settling fake's results are `FAKE_SYNTHETIC` (the label the lane's step records), any other client's `LIVE_PROVIDER`; the lane's step and the composed reconciler both read it, so they cannot disagree. No edit to `S/llm/reconciler.py` | a B3 call settled by the scheduler's recovery is `LIVE_PROVIDER` in offline mode. *(As built, P0.6:)* `story_gateway_provenance(gateway)` answers by the gateway's own type — the auto-settling offline fake is `FAKE_SYNTHETIC`, any other client `LIVE_PROVIDER` — and the lane's step reads the same function, so the two writers cannot disagree; `LlmReconciler`'s own default is not edited |
| P0.6-2 | `S/pipeline/handlers.py:101-132` (`build_story_gateway`'s `request_for`) | A frozen request is not proof of submission. The resolver becomes `accepted_request_text(db, invocation_id)`: the frozen request ONLY when the operation that froze it has left the pre-accept states — its `provider_operations.state` is one the step records after the gateway's `accept` returned (`SUBMITTED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`) — else `None`, which the fake answers as 404. So the reconciler settles a `PENDING_SUBMIT` operation `NOT_FOUND`, the janitor requeues, and the next claim re-admits it through the admission fence and submits it once. The fake itself is not edited (its contract — a resolver returning the persisted request, `None` when there is none to reconstruct — is unchanged) | kill between persist and accept → today the call is `SUBMITTED` and a `DONE` result is consumed. *(As built, P0.6:)* the pre-accept states are exactly no operation, `PENDING_SUBMIT` and `REFUSED_PRELAUNCH`; `S/testing/fakes/llm_gateway.py` is not edited |
| P0.6-3 | `S/pipeline/mocks.py:395-401` (`mock_bible_output`'s fixed extras role) | The offline generator's extras key can never equal a cast key: when `market-crowd` is taken by the approved proposal's cast it takes the first free `market-crowd-<k>` (`_free_extras_key`). B3's critic rule stays (the duplicate-key negative control is still refused) | a proposal with a `market-crowd` principal → the bible is blocked today (`FAILED … attempt 3: [CRITICAL] BIBLE_CAST_KEY_COLLISION at extras_roles[0].role_key`) |

---

## 13. Lock rows (cited in v1.4.1's vocabulary; the file is not edited)

| B4 transaction | Chain | Rank reading |
|---|---|---|
| the episode completion | §8.1 steps 1–8 | #2a FOR UPDATE → fence (SHARE, re-entrant) → **no #4** → #5 via `finish_in` (FOR UPDATE first; `_check_ownership()` first; never `lease_guard` SHARE first, LO-5) → the L27-guarded `v3_story_documents` writes → plain reads → `enqueue` (INSERT; the fence's SHARE re-entrant; `seasons` a plain read there) → the L2 leaf hops inside those steps |
| each replacement factory | §10 | inside `retry_failed`'s own transaction under the #2a track it locks (B2's F3 shape); the generation-round row is L27-guarded |
| prompt registration | §2.6 | its own short transaction, unguarded (`v3_llm_prompts` is deliberately not in `L27_GUARDED_TABLES`) |

After the first L2 hop no new ranked waiting acquisition follows: every later lock is a re-entrant
take of a held row or an INSERT (LOCK-ORDER §2, the A6b confirmation). **No transaction needs a rank
or guard v1.4.1 lacks — LOCK-ORDER proposals: none.**

---

## 14. Shared surfaces and shared test files

**Shared code** (each strictly additive; every edit is listed in the report):

| File | Edit | Package |
|---|---|---|
| `S/contracts/v3_story.py` | the three optional pins (§1) and the two carrier fields with their validators | P1, P5 |
| `S/story_v3/bible.py` | `_enqueue_episode_one`'s three pins — B3's file, nothing else | P1 |
| `S/llm/step.py` | the seam's observation predicate and its contract comment (§12, P0.5-1) | P0.5 |
| `S/story_v3/propose.py` | the distinctness rule (§12, P0.5-2 and -3) | P0.5 |
| `S/story_v3/lock_gate.py` | the duplicate-key refusal (§12, P0.5-4) | P0.5 |
| `S/pipeline/mocks.py` | the count read (P0.5-5), the extras key (P0.6-3), the three mock outputs, `_DISPATCH`, `__all__` | P0.5, P0.6, P1 |
| `S/pipeline/handlers.py` | `story_gateway_provenance` and `accepted_request_text` (P0.6-1, -2); the lane's plan handler | P0.6, P4 |
| `S/pipeline/world.py` | the reconciler's provenance (P0.6-1); the registration, the binding, the declared types | P0.6, P1, P4 |
| `S/api/compose.py` | the registration and the binding | P1, P4 |
| `S/pipeline/production.py` | `register_b4_prompts(db)` beside B3's (one import, one call) — the third composition (§2.6) | P1 |
| `S/config.py` | the one field and its `from_env` line | P6 |

**Expected untouched:** `S/core/jobs.py`, `S/workers/runtime.py`, `S/core/` (every module),
`S/api/serve.py`, `S/review/v3_api.py`, `S/contracts/v3.py`, `S/contracts/jobs.py`,
`S/story/` (import only), `S/story_v3/prompts_b2.py` and `prompts_b3.py` (byte-identical),
`bible_critic.py`, `tiers.py`, `promote_profile.py`, `demands.py`, `store.py`, `prompts.py`,
`S/testing/fakes/llm_gateway.py`, `S/llm/reconciler.py`, the record models beyond the step-input
additions, `tests/lock_tracer.py`, `LOCK-ORDER.md`, `v2_contract_documents`, the V1/V2 contract
modules, every applied migration byte.

**Shared test files** (additions beside existing cases — never a weakening; each a listed row):

- `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction narrows to the still-handlerless
  one (`{"story_v3.season_critic"}`); its positive set gains `story_v3.plan_episode`.
- `X/integration/v3/test_story_v3_bible.py:197` — the absence pin flips to a presence pin.
- `X/integration/v3/test_b3_end_to_end.py` — `_composed` drops `story_v3.plan_episode` (one line,
  with a comment), so its QUEUED pins, its call kinds and its documents stay exactly as written.
  *(As built, P4: `handlers.pop("story_v3.plan_episode", None)` — a no-op on a tree without the
  handler, so the file is green before and after P4.)*
- `X/integration/v3/test_lock_order.py` — the episode completion chain's conformance, its LO-3
  negative control and its "no #4" probe, appended. *(As built, P4: three tests —
  `test_b4_episode_completion_chain_conforms_with_no_lo1_or_lo5_event`,
  `test_an_episode_document_locked_before_its_scope_track_is_an_lo3_breach` and
  `test_b4_episode_completion_never_takes_the_season_row`, whose positive control is the bible
  completion.)*
- `X/integration/v3/test_commands.py`, `X/unit/api/test_serve_entries.py` and
  `X/integration/v3/test_discriminator.py` stay **unedited**.

**New files:** `S/story_v3/prompts_b4.py`, `episode_assembly.py`, `episode_critic.py`,
`episode_join.py`, `plan_episode.py`; `X/integration/v3/b4_support.py` (a TEST-helper module,
imported and never collected — `b3_support`'s precedent: the drive-to-episode-one helpers, the
output builders, the call-id helpers, and the OB-3 oracle that maps EVERY `story-v3-*` call kind of
B2–B4 and skips none); the test files of §15.

**As built (P2–P3).** `X/integration/v3/b4_support.py` also holds the fixtures every pure B4 test
module binds by name — `world`, the module-scoped `canon` (one database and one real scope for the
tests that only read) and the autouse `every_frozen_call_passes_ob3` — and the generic builders:
`assemble_mock(db, scope, n, *, previous, predecessor, mutate, bible)` (one episode from the lane's
mock wire through the real assembly), `assemble_chain(db, scope, k, *, mutate)` (episodes 1..k in
order), `assembly_inputs`, `mock_translation`, `wire_lines`, `put` / `wire_path` (a wire path and
its name in the assembly's vocabulary), `refused` (the `EpisodeOutputInvalid` a wire raises),
`wide_bible`, `show` / `dress` / `reveal` / `speak_off_stage` / `psychology_entry` / `rewire` /
`wire_effect` (wire edits), `cast_id`, `plan_input`, `persist_episode`; for the critic, `critique`
and `unvalidated` (a real record copied WITHOUT validation — what a re-stated model rule is proved
on) beside `resealed_record` (through the model).

**As built (P4).** `S/story_v3/episode_join.py` and `S/story_v3/plan_episode.py` are new.
`S/pipeline/handlers.py` — the lane's plan handler over the composed `story_step` and gateway (one
import, one block, one comment line). `S/pipeline/world.py` — `v3_job_types` declares the four types its
own handler set serves and `bind_plan_replacement(db, jobs)` beside B3's. `S/api/compose.py` — the same
binding. `S/pipeline/production.py` is untouched in P4 (no story handler and no binding there, as for
B3). `b4_support.py` grew the P4 helpers: `plan_world` (the real handler over a PRIVATE gateway — no
admission fence; `composed_plan` is the composed one), `plan_jobs` / `plan_job` / `critic_jobs` /
`episode_documents` / `stored_record` (each taking a scope or a season id), `architect_invocation` /
`translation_invocation`, `mock_wire`, `script_output`, `cancel_plan_job`, `enqueue_plan`,
`drive_plan`, `plan_chain`, `run_to_terminal`, `function_names`.

---

## 15. Test homes

The OB-3 oracle runs over every frozen call in every B4 test file (an autouse fixture in each):
for each `story-v3-*` invocation, the owning job's step input carries the matching pin, that
`(prompt_id, version)` is registered with the pinned hash, and the frozen prompt is a render of
exactly that registered text (`b3_support.assert_render_of`, imported).

| File | Covers |
|---|---|
| `X/integration/v3/test_b2_carry_over.py`, `X/unit/pipeline/test_b2_carry_over_pure.py` | P0.5: each of the five findings, red on a pristine export of the base, through the real surfaces (and the pure functions) |
| `X/integration/v3/test_b3_carry_over.py`, `X/unit/pipeline/test_b3_carry_over_pure.py` | P0.6: each of the three |
| `test_v3_episode_prompts.py` (P1) | registration idempotent, `owner_package='B4'`, twice without conflict; each render's byte-for-byte oracle; the delimited framing (a marker string and an instruction-like sentence reach the model verbatim and forge no line); one-pass substitution; each mock output satisfies its frozen schema; the dispatch answers each B4 kind and an echoed marker never changes it; the mock architect's runtime in the band at n = 1 and n > 1; the three pins on B3's continuation; a step input without a pin still validates; each composition registers the B4 prompts |
| `test_v3_episode_assembly.py` (P2) | *(as built: a module-scoped `canon` fixture — one database and one scope, built once through the real surfaces, for every test that only READS; a test that writes takes its own. B-T6-f's boundaries as the tests reach them: the runtime 104_999 / 105_000 / 135_000 / 135_001 through re-planned holds; the recap 10_000 / 10_001 through a re-planned predecessor; the CTA 5_000 / 5_300 through the assembly, and the model's exact 5_000 / 5_001 on `CallToActionV3` — 5_001 is not a value the stamp can produce, `estimate_line_ms` moving in 300 ms steps.)* the wire's keys become exactly the demand ids `demands.py` mints; the model never supplies an id, an estimate or a version; B-T6-f at the assembly's boundaries (runtime 105_000/135_000 and one millisecond beyond each; the recap 10_000/10_001; the CTA 5_000/5_001); `SAME` and `@k`; the translation coverage; continuity per field with mutation sensitivity; chaining 1..k equals the fold; the state read back equals the derived one; a colliding key refused `[extra-extra \| extra-principal]`; fact 14's same-version rule |
| `test_v3_episode_critic.py` (P3) | over model-VALID packs, each injected defect flipping the verdict and its twin passing: a clean pack; a visible character without wardrobe; an unknown speaker and an extras key neither declared nor seen; a missing ZH text; a premature reveal; a leaked fact; a `[TBD]` in each render-required field and one elsewhere; a recap beat and a recap line absent from the predecessor; a prop whose first entry contradicts the previous state; a `night` scene at 14:00; a missing psychology entry for a speaking supporting character; deterministic order |
| `test_story_v3_plan_episode.py` (P4) | the happy path for episode 1; the last episode → exactly one `story_v3.season_critic` QUEUED; the crash case with settled-output replay; the stale fence; the composed step's fence on a repair attempt; the name-lock loss; the missing-pin and tampered-pin refusals and the pinned-version render; the Retry and its double-click in both compositions; a `QUOTA_5H` refusal on each call → parked, `WAITING_QUOTA`, nothing written, then completes; a `PROVIDER_RATE_LIMITED` refusal → `WAITING_PROVIDER`; an invalid architect output, an invalid translation output and a translation-only repair; three invalid attempts → `FAILED`, `BLOCKED (failed)`, nothing written; the in-flight call settled before the fence refuses; a mid-call crash resumed by `logical_call_id` with one accept; a completed episode never re-planned by replay; the claim-availability flip; an unknown output field refused; a fresh worker polls an earlier worker's call, for each B4 kind; the frozen architect prompt carries the previous state and the season plan; `test_lock_order.py`'s conformance |
| `test_v3_episode_join.py` (P5) | the whole initial chain 1..N through the real handler; a two-member round completing concurrently → one critic job; a member FAILED or CANCELLED stale → nothing, then its Retry → one critic job; death mid-chain → recovery → exactly one `plan_episode(k+1)`; two concurrent completions of one member → one continuation; a scoped round stops at its last member; a later round without its carrier enqueues nothing and says why; a carrier with one field refused by the model; the critic job's work id and no pin |
| `test_v3_episode_critic_switch.py` (P6) | `from_env({})` False, `true` True, an invalid value refused; off: no critic invocation frozen; on: one critic call per content attempt with its pinned prompt and a fresh id; a CRITICAL repairs and a MAJOR passes; its call deferred → parked; its call invalid → an invalid attempt; its input is the real candidate |
| `test_b_t5_planning_role.py` (P7) | B-T5, every clause (§11) |
| `test_b4_end_to_end.py` (P8) | intake → propose → LOCK Approve (the real decision route) → bible → episodes 1..N through the staging worker's own two calls with no scripting → exactly one `story_v3.season_critic` QUEUED and still QUEUED; the switch off and on; a worker restart mid-chain; the staging app's routes carry the path and add no route; `B_T5_CLAUSES` and `B_T6_CLAUSES`; the reconciler reconstructs B4's calls |

**As built (P4).** `test_story_v3_plan_episode.py` (37 cases; every test WRITES, so each takes its
own `db` and `world`): the whole initial chain of 20 episodes through the composed worker with nothing
scripted (about 17 s) is the proof that the last episode's completion enqueues exactly one
`story_v3.season_critic` job and that the chain never passes N; a `plan_episode` step input re-enqueued
with another generation round is how a test sets other pins (job inputs are immutable). A quota refusal
is driven on EACH call; the provider-reason park is driven as the gateway being unreachable — through
the step THAT is the reachable provider-reason deferral (`GATEWAY_UNAVAILABLE`; A0's own
`_REFUSAL_TO_DEFER` has no entry for `PROVIDER_RATE_LIMITED`, which A1's view alone maps — recorded as a
finding, not edited).

**As built (P5).** `S/contracts/v3_story.py` — the two carrier fields and their three model rules on `PlanEpisodeStepInput` ONLY (§1). `S/story_v3/episode_join.py` — `round_members`, the carrier-aware `fail_closed_reason`, the carrier on both continuations. `test_lock_order.py` — a FOURTH case, the TERMINAL continuation's chain under the tracer. `b4_support.py` — the P5 helpers: `enqueue_round` (a later round the way B5 will enqueue it: `members`, `only` for a serially produced round, `origin` for the cause, `carrier=False` for a job without one), `wire_for` (the lane's mock wire over the PERSISTED previous state and predecessor pack — the valid wire for a re-plan or for any episode after the first), `planned_through(db, world, upto)`, `claim` (the real `JobService.claim` on one job), `candidate` (the real assembly over the persisted records), `complete` (the real `complete_episode` on a claimed context); round-aware (`round_no`). `test_v3_episode_join.py` (42 cases) is §15's P5 row: a later round is enqueued in two steps under ONE cause wherever a member must be out of the way before its sibling is driven through the runtime (a parked job's cycle would otherwise claim the sibling).

**As built (P6).** `S/config.py` — the one field and its `from_env` line. `S/story_v3/episode_critic.py`
— `llm_episode_findings` and `_slug`. `S/story_v3/plan_episode.py` — the critic call, its constants and
step (4) of the loop. `b4_support.py` — `switched(world, on)` (a COPY of the settings: `Settings` is
frozen), `critic_invocation`, `finding`, `drive_critic`, `drive_plan_with_critic`; `plan_world` takes
`settings=`. `test_v3_episode_critic_switch.py` (11 cases) is §15's P6 row.

**As built (P7).** No production file. New `X/integration/v3/test_b_t5_planning_role.py` (15 cases) — §11.

**As built (P8).** No production file. New `X/integration/v3/test_b4_end_to_end.py` (11 cases) — §15's P8 row, through the composed world with NOTHING scripted:

- *The staging APP and the staging WORKER, literally* — `serve._build_app(world)` serves the owner's
  two commands (`POST /v3/intake`; the LOCK Approve through the decision route the UI calls, the same
  `V3DecisionCommand` `b3_support.lock_approve_command` builds) and `build_handlers(world)` +
  `world.runtime(handlers)` run every job they queue to exactly ONE `story_v3.season_critic`, still
  QUEUED after ten further cycles. The route set is EXACTLY B2's fifty-three (`B2_HEAD_ROUTES`, 22
  V3): B4 adds no route.
- *The switch, end to end* — `test_the_whole_path_runs_end_to_end_with_the_episode_critic_off_and_on`
  `[off|on]` over an indirect `switch_world` fixture. **One composed world per database, always:** the
  offline world's ids are SEQUENTIAL (`world.py:448` `SequentialIds("pipeline")`), so a second world
  built over a database the first already minted ids in re-mints them — an earlier session's attempt at
  one test driving two worlds failed the chain on `jobs_pkey` (the job `FAILED`,
  `DUPLICATE_SEMANTIC_KEY`). A test that needs the other switch value takes the other case's own
  database. `[on]` builds the settings the way the worker gets the switch: the environment variable's
  value, read through `from_env`.
- *A restart mid-chain* — the composition rebuilt from nothing after EVERY cycle (no gateway record,
  handler or runtime survives) still reaches exactly N members and one critic job, with no call made
  twice (one architect, one translation and one bible call per episode).
- *The composed reconciler on each B4 call kind* — `test_the_reconciler_reconstructs_b4_calls`
  `[architect|translation|episode-critic]`: a call recorded `SUBMITTED` by a worker that died before
  parking the job is `DONE_SETTLED` by the scheduler's reconciler (never `VANISHED_UNKNOWN`), and a
  fresh worker replays it — the episode completes once, the call is never accepted or polled again.
- *The clause maps in code* — `B_T5_CLAUSES` (the brief's eight rows: seven with their cases in
  `test_b_t5_planning_role.py`, and the statement-capture clause DROPPED by OB-16 (a), naming only
  its guard `test_nothing_in_the_role_tests_captures_statements`); `B_T6_CLAUSES` (thirteen clauses,
  each with B4's own tests in a B4 module or `test_lock_order.py`); `B_T6_ALREADY_TESTED` — the split
  (nine clauses A1's, B1's, B2's and B3's builds already test, with their tests); and
  `B_T6_FIRST_PROVED_BY_B4` — the three nothing had tested: the episode critic default-off, two
  concurrent completions, a failed or cancelled sibling. (The OB-3 clause is BOTH already tested — by
  B2's and B3's own oracles, which skip each other's kinds — and completed by B4's, which maps every
  kind.) A home is `(the module under tests/, the test)`; the tests read each module's SOURCE, so a
  name that disappears fails the map.
- *The OB-3 oracle itself* — `test_the_ob3_oracle_is_autouse_in_every_b4_test_module_and_skips_no_call_kind`:
  each of B4's eight test modules binds the one oracle autouse (the shared fixture by name, or a
  module's own autouse fixture that calls it — `test_v3_episode_prompts.py`'s form), the seven call
  kinds of B2–B4 each resolve to the step-input attribute that pins them (the FIRST matching prefix
  is the most specific: the bible critic never reads the bible's pin), and a kind the oracle does
  not map FAILS BY NAME over a row stub (`story-v3-season-critic:` — the call B5 will freeze first).
- `B4_E2E_MUTATION=no-plan-handler` is the build's own non-vacuity knob (never set in a gate): it
  drops the plan handler from the composition, and the seven end-to-end cases go red while the four
  clause cases stay green. P8 changes no production code, so its file is GREEN on a pristine export of
  the P7 head by nature (the report has both lines).

### The lessons L23–L25 (B3's fix round and check, `chains/b3/FIX1_FINAL.md`, `CHECK.md`)

| # | Source — what was found | B4's requirement | Proof → package |
|---|---|---|---|
| L23 | B3 fix `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | Every composition that can reach a B4 pin resolver registers B4's prompts — all three call sites of `register_b3_prompts` (§2.6) | `test_v3_episode_prompts.py::test_each_composition_registers_the_b4_prompts` → P1 |
| L24 | B3 fix `handlers.py:681` — the reconciler's empty gateway | B4's kinds ride the one request-reconstructing gateway the reconciler shares; the reconciler labels what it settles with the gateway's own provenance (§12, P0.6-1) | `test_b4_end_to_end.py::test_the_reconciler_reconstructs_b4_calls` → P8; `test_b3_carry_over.py` → P0.6 |
| L25 | B3 fix `tiers.py:222` / `bible.py:799` — a key declared twice; a decision keyed on the track state alone | B4's cast index refuses an ambiguous key before any model call (§3.2); B4's join keys on the persisted round — the carrier and the member ledger — never on the planning state (§9) | `test_v3_episode_assembly.py::test_a_colliding_key_is_refused` → P2; `test_v3_episode_join.py::test_a_scoped_round_stops_at_its_last_member` → P5 |

---

## 16. Hand-off seam points for the next briefs

Each is restated with its `file:line` in the report once the code exists.

| For | Where | What |
|---|---|---|
| B5 | `plan_episode.py` — the terminal `story_v3.season_critic` enqueue (§9) | B4 enqueues the critic job UNPINNED; B5 adds its pin to `SeasonCriticStepInput` and stamps it at this site |
| B5 | `PlanEpisodeStepInput.repair_origin` / `authorized_episode_numbers` and the cause rule (§1, §9) | every later-round producer sets BOTH carrier fields on every member and gives every member one shared `causation_id` (its approval event or its critic job) — a member without them is continued by nothing |
| B5 | `episode_join.next_critic_round` (§9) | the ONE function that resolves a later round's critic round; B5 may replace it |
| B5 | `episode_join.decide_continuation` (§9) | the single pure seam where B5's stopping decision goes (OR-4: the carrier is a ceiling) |
| B5 | `episode_assembly.derive_continuity(previous, pack)`, `continuity_fields`, `chain_continuity`, `continuity_record` and `load_plan_job_inputs`; `episode_critic.critique_episode(candidate, *, previous, predecessor, bible)`, `report_findings`, `EpisodeFinding`, `RULE_ORDER`, `LIGHT_STATE_WINDOWS`, `RENDER_REQUIRED_FIELDS` | the derivation the §6.2 rules and the closure revalidation read (`chain_continuity` is the fold over a bound set); the read phase a later round's producer reuses; the per-episode critic the §6.1 re-check imports |
| B5 | the episode critic report's shape (§7) | `critic:<scope>:<n>`, scope `episode`, `CriticFindingV3` targets, `llm-` prefixed LLM rule ids, an honest empty report for a clean episode |
| B5 | `prompts_b4.render_architect_prompt`'s previous-findings block (§2.3) | OR-5 A: a Revise's notes may ride it as value lines behind a carrier B5 adds; the v1 text needs no change |

---

## 17. Not in B4

Everything in the brief's "Not in B4": the planning edges (B4 activates none); `create_v3_season_in`;
the CD7 enqueue; the B-T1/B-T2 oracle beyond not regressing it; every B5 package (the season critic
and its handler and prompt, repair rounds and the six/seven boundary, closure revalidation, the
demand list and the `EXTRAS_ROLE → CHARACTER` merge, `StoryLockBindingV3`, the STORY LOCK handler,
episode rows and `v3_episode_story_bindings`, tier revalidation, the promotion caller and fan-in
join, a bible round k+1, §6.2's rules, every producer of a later `plan_episode` round,
`reopen_v3_gate` at STORY LOCK, migration 0084); B6's tabs; B7's deferred items; the moot pair
(`propose.py:309`, `:218` — not rebuilt, not worked around); a production DB role for planning
(report proposal only); B2's and B3's remaining card items; any consumer migration; any edit to
`LOCK-ORDER.md`, `v2_contract_documents`, the V1/V2 contract modules, A1/A2/A3 behaviour, the D5
seam code, any applied migration byte; the UI.

---

## 18. The fix round (27 Nov 2026) — the nine BLOCKING findings on `8ebf1c8`

One fix round on the review of head `8ebf1c8` (`chains/b4/REVIEW.md`, `FIX_BRIEF.md`): exactly the
nine findings, each with one red test before and green after, nothing else. Where a row below
differs from a section above, the row is authority. Every red line below was taken on a PRISTINE
export of `8ebf1c8` (`git archive`, the final test files copied in, `microdrama` imported from the
export) and is an assertion or the product's own refusal — never an import error.

### 18.1 The nine findings

| # | The finding (the review's site) | What changed | The test, and its red line on `8ebf1c8` |
|---|---|---|---|
| 1 | A `PROVIDER_RATE_LIMITED` refusal projected `WAITING_QUOTA` (`S/llm/step.py:71`) | `_REFUSAL_TO_DEFER` gains `"PROVIDER_RATE_LIMITED": DeferReason.PROVIDER_RATE_LIMITED`. The step and the reconciler (it imports the same map) defer under the provider reason; the waiting view maps it to `WAITING_PROVIDER`. Nothing else in the map moved. | `test_story_v3_plan_episode.py::test_a_provider_rate_limited_refusal_parks_the_job_as_waiting_provider[architect\|translation]` — red: `defer_reason` read `QUOTA_UNREADABLE`, the wait `WAITING_QUOTA` |
| 2 | A call the composed gateway ACCEPTED, the worker dead before its step recorded `SUBMITTED`, was recovered as `NOT_FOUND` and POSTed twice (`S/pipeline/handlers.py:138`) | The gateway's accept now leaves a durable trace. `build_story_gateway` returns the per-kind fake with one addition (a subclass defined in the builder): an accept that is not a refusal calls `_record_gateway_accept` BEFORE it is answered — a one-column `UPDATE provider_operations SET external_id = <the invocation id> … WHERE state = 'PENDING_SUBMIT'`, i.e. only the operation the step has recorded nothing for. `gateway_holds_call(db, invocation_id)` is true when the step recorded the operation past its pre-accept states (P0.6-2, unchanged) OR the operation is `PENDING_SUBMIT` and carries that record; `accepted_request_text` answers the frozen request for a held call only. Why this shape: the real gateway writes `ACCEPTED` to its own ledger when it accepts and recovery asks it (§4.2: the same id and hash returns the current record); in-process the fake's records die with the worker, so the accept must be on record in the database. `external_id` is the provider's id for the operation — "persisted as soon as it is known" — and the step's `SUBMITTED` recording writes the same value a moment later. The fake (`S/testing/fakes/llm_gateway.py`) is unedited. P0.6-2 stands: a request frozen and never accepted leaves no record (`NOT_FOUND` → admitted through the fence → submitted once). | `test_b4_end_to_end.py::test_a_call_the_gateway_accepted_is_never_submitted_twice_when_the_worker_dies_unrecorded[architect\|translation\|episode-critic]` — red: the reconciler's action `('PENDING_SUBMIT', None, 'NOT_FOUND_SETTLED')`; green: `('PENDING_SUBMIT', 'DONE', 'SUBMITTED_WAIT')`, and the replacement POLLS (0 accepts on the fresh gateway, the 1 accept on the one that made it) |
| 3 | Turning the critic off while its call was in flight skipped settlement; `finish_in` answered `NEEDS_RECONCILIATION` and the completion went on (`S/story_v3/plan_episode.py:350`) | Two guards. (a) A critic call an EARLIER dispatch froze is driven whatever the switch reads NOW (`_critic_call_frozen`: an `llm_invocations` row exists for this attempt's critic id); its verdict stands for the candidate it judged — a MINOR passes and rides the report, a CRITICAL repairs — and no NEW call is frozen while the switch is off. Read: the switch is read at dispatch for whether to MAKE a call; a call already made is settled, never abandoned. (b) `complete_episode` stops at the seam's own answer: a job `finish_in` did not finish `SUCCEEDED` (its in-flight rule quarantined it) raises `Conflict` inside the transaction — nothing written, nothing enqueued, the call still in flight — and the runtime finishes the job as it finishes any handler that could not complete. | `test_v3_episode_critic_switch.py::test_a_critic_call_in_flight_is_settled_when_the_switch_is_turned_off[MINOR\|CRITICAL]` — red: the job `NEEDS_RECONCILIATION` / `IN_FLIGHT_PROVIDER_OPERATION`, the critic operation still `SUBMITTED`, the three documents committed. `test_story_v3_plan_episode.py::test_the_completion_writes_nothing_when_its_job_cannot_finish` — red: no refusal; the pack, the state and the report landed under a quarantined job |
| 4 | The ledger counted any `SUCCEEDED` job as a finished member without reading its documents (`S/story_v3/episode_join.py:150`) | The ledger reads the documents beside the jobs (`_completed_episodes`) — the brief's rule already said so. A member is DONE only when a SUCCEEDED job's persisted result names `pack_version`, `continuity_version` and `critic_version` and all three are installed at those versions; a member whose SUCCEEDED job installed nothing (reconciliation's `SUCCEEDED` certifies a job's outputs and installs nothing) reads BLOCKED. `member_status` stays the pure fold of the job states. | `test_v3_episode_join.py::test_a_member_resolved_succeeded_without_its_documents_never_satisfies_the_join` — red: the sibling's completion enqueued the season critic with that member missing |
| 5 | The completion never rechecked the predecessor the candidate was assembled from (`S/story_v3/plan_episode.py:475`) | `AssembledEpisode` remembers what it was assembled from (`previous`, `predecessor_version`). `complete_episode` calls `_require_predecessor_standing` under the held #2a row, before `finish_in`: (1) in a round whose authorized set also holds episode n−1, that member must already be DONE (read through the ledger); (2) the previous state on record must equal the candidate's, and the predecessor pack's current version must be the one the candidate was assembled on. A refusal raises `PredecessorSuperseded` (a `Conflict`, code `EPISODE_PREDECESSOR_SUPERSEDED`): nothing written, nothing continued; the job FAILS under that code → `BLOCKED (failed)`; the operator's Retry is a replacement at a fresh generation identity, which re-plans on the predecessor that stands then. Episode 1 has no predecessor. Why the job fails rather than re-plans: its frozen calls can never re-freeze different bytes. | `test_v3_episode_join.py::test_a_member_built_on_a_predecessor_its_own_round_superseded_is_never_written_as_current` — the window INSIDE one claim: the claim reads the round's first episode 2, member 2 completes before the completion; red: the stale candidate landed as current (pack 3 at version 2 with its recap on the superseded pack). `test_v3_episode_join.py::test_a_member_does_not_complete_before_its_own_predecessor_member_does` — the other order; red: no refusal |
| 6 | The frozen critic schema admitted a `MINOR` finding with empty `target` and `evidence`; the report's validation then failed the job at the completion, outside the ladder (`S/story_v3/prompts_b4.py:624`) | `target` and `evidence` carry `minLength: 1` (a supported keyword): an empty one is `INVALID_OUTPUT` at settlement — an invalid attempt in the ladder like every other malformed output. The prompt TEXT and its registration are unchanged (the schema is not registered). | `test_v3_episode_critic_switch.py::test_a_critic_finding_with_an_empty_target_or_evidence_is_an_invalid_attempt` — red: the schema admits it; the job FAILED `ValidationError` at once |
| 7 | The cast index refused a location key equal to a cast key (`S/story_v3/episode_assembly.py:168`) | `build_cast_index` claims CAST keys (characters and extras roles — one namespace; those still collide) and LOCATION keys separately. `CastIndex.names` is keyed by id: it merged the cast and the locations BY KEY and dropped one of the two ids. | `test_v3_episode_assembly.py::test_a_location_key_that_equals_a_cast_key_is_no_collision` — red: `Conflict`, "declared twice". `test_story_v3_plan_episode.py::test_an_episode_of_a_bible_with_a_character_named_like_its_location_is_planned` — red: episode one FAILED `CONFLICT` before any model call |
| 8 | Whitespace-only dialogue passed the TH, EN and ZH checks (`S/story_v3/episode_critic.py:365`) | Rule 4 reads a text that is only whitespace as missing (`.strip()`). | `test_v3_episode_critic.py::test_a_whitespace_only_text_is_a_missing_text[…12 cases…]` — red: no finding. `test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted` — red: the episode was persisted as complete with the blank line |
| 9 | Identical proposals titled `Proposal` and `Proposal I` were distinct (`S/story_v3/propose.py:255`) | A standalone Roman numeral is SET ASIDE like the single-letter label — the brief's P0.5 default — and no longer folded into a digit run: the optional ordinal no longer changes the comparison shape. `Proposal`, `Proposal I` and `Proposal II` are one option; digits stay (P0.5 item 2). | `X/unit/pipeline/test_b2_carry_over_pure.py::test_an_optional_roman_ordinal_never_makes_one_story_two_options[…3 cases…]` — red: `0 == 1`. `test_b2_carry_over.py::test_an_untitled_twin_of_a_roman_titled_proposal_is_refused_as_one_story[…2 cases…]` — red: the twins opened LOCK |

Each guard of a multi-guard fix was shown to be needed: on copies with ONE guard reverted, the test
of that guard went red (3a and 3b; 5's two rules; 7's two sites).

### 18.2 Two existing join tests moved to members that are not each other's predecessor

`test_two_members_completing_concurrently_enqueue_exactly_one_critic_job` (B-T6-i) now plans
episodes 1 and 3, and `test_a_failed_or_cancelled_member_never_satisfies_the_join` (B-T6-k)
episodes 2 and 4. Their old pair, (2, 3), is ADJACENT: member 3's pack rests on the episode 2 the
same round re-plans, and the pair completed in the order rule 5 now refuses (3 completing on the
predecessor the round was about to replace). No assertion was weakened: both tests are green on
`8ebf1c8` and after the round; the adjacent pair is the two tests of finding 5.

### 18.3 Shared-surface edits of the round

- `S/llm/step.py` — the refusal map, one entry: A0's module, B4's second edit to it (the first was
  P0.5's seam). A0's and A3's suites re-green (`tests/unit/llm`, `tests/unit/core`).
- `S/pipeline/handlers.py` — `gateway_holds_call`, `_record_gateway_accept`, and the builder's
  gateway class. `_record_gateway_accept` is the one write to `provider_operations` outside
  `core/provider_ops.py`: one nullable column on one row, no state change, no revision bump, no
  event, in its own short transaction on the step's accept path. `record_result` — the state
  machine — is not touched and writes the same value.
- Shared test files: the two join tests of §18.2; `B_T6_CLAUSES` gains two named tests (the
  provider-reason test and the accepted-unrecorded test).
- Untouched: `S/testing/fakes/llm_gateway.py`, `S/core/`, `S/workers/`, `prompts_b2.py`,
  `prompts_b3.py`, every migration and generated contract (`make contracts-check` 146 / 118 / 190).

### 18.4 Lock rows

No new lock and no proposal. The ledger's document read and the predecessor recheck are plain
reads under the #2a row the completion already holds (now both before and after `finish_in`); the
accept record is a one-row UPDATE in its own short transaction.

### 18.5 Hand-off for B5 (new in this round)

- A producer that enqueues ADJACENT members of one round at once races them: whichever completes
  second is refused with `EPISODE_PREDECESSOR_SUPERSEDED` and needs a Retry. Enqueue adjacent
  members one at a time — the join enqueues the next member itself — or expect that Retry.
- The ledger's DONE needs the documents. Nothing may mark a plan job `SUCCEEDED` without
  `complete_episode`: reconciliation's `SUCCEEDED` leaves its member BLOCKED on purpose.

### 18.6 Pending-ruling item (new in this round)

- The composed gateway's accepts are on record at `provider_operations.external_id`. A journal of
  its own (a column, or a table) is a migration B4 may not own. Proposed DDL if wanted:
  `ALTER TABLE provider_operations ADD COLUMN gateway_accepted_at timestamptz;` — set by the
  composed gateway at accept, read by `gateway_holds_call`, and the `external_id` record retired.

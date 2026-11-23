PHASE B v0.7: DONE

# Phase B spec v0.7 — Opus review + operator rulings applied (report)

Job: docs-only, 22 Nov 2026 (GLM). Inputs: `opus-review-phase-B.md` (verdict SOUND WITH FIXES;
BLOCKING 4 · SHOULD 8 · CUT 4 · OPERATOR 1 — 17 findings) and `DECISIONS.md` §"Phase B: Opus review
rulings (operator, 22 Nov)". Files changed: `phase-B-spec.md` (v0.6 → **v0.7**),
`B1-design-note.md` (v0.3 → **v0.4**), `B5-design-note.md` (v0.3 → **v0.4**),
`LOCK-ORDER.md` (v1.4 → **v1.4.1**), `SPEC-v3.md` (§15 deferral paragraph only). Nothing committed
(the orchestrator commits on accept). Code baseline for every anchor this job touched:
`9757d42` (verified: migration tail `0070`; `runtime.py:412` = `self._finish(job, outcome, now=now)`).

**Counts: 17 findings applied, 0 skipped** (OB-1..OB-11, OB-17; OB-12 (a), OB-13 (a), OB-14 (a),
OB-15 **(b) keep**, OB-16 (a)), plus one folded-in cross-phase request applied (OF-3) and two
confirmed by findings (CD7 via OB-8, ED2 via OB-17).

## Findings

| ID | Severity / ruling | Applied | Sections changed |
|----|-------------------|---------|------------------|
| OB-1 | BLOCKING | ✅ | §2.4 D5 (exact "**Mechanism (pinned).**" replacement: `CompletedInTransaction(job_id)` + `JobService.finish_in(tx, …)`; the v1.4 chain #2a (→#2b) → fence → #4-if-advancing → #5 via `finish_in` (FOR UPDATE first, LO-5) → `v3_story_documents` → join read → `advance_planning`/`open_gate` → enqueue → L2 leaf last); §7.1 (same pinned text replaces the old seam sentence); B-T6 (+ "never finished twice; tracer records the §7.1 chain with no LO-1/LO-5 event"); B1 §5 D5 row + §8 D5 row (the chain + anchors); B5 §1 phase 2 + §9 "phase 2" row (same) |
| OB-2 | BLOCKING (narrowed) | ✅ | §2 (exact replacement: record rules, not locking — caller's transaction, no advisory lock, L27 guard); LOCK-ORDER §3 (+ the **(v1.4, B)** guard row, exact text) + §8 (row 1.4.1); B1 §2.2 (the store drops V2's seed-0 advisory + `FOR UPDATE`, verbatim anchors `:65`/`:70`) + §8 row 1 (the build registers `v3_story_documents`, `v3_episode_story_bindings`, the B-2 generation-round rows in `tests/lock_tracer.py` as L27-guarded, not LEAF, not unregistered) |
| OB-3 | BLOCKING | ✅ | §7.4 (exact replacement: prompt pinned **beside** the frozen call — step-input `prompt_ref`; A0's `FrozenLlmCall` unchanged); B-T6 (exact `prompt_ref`/re-render oracle); §7.3 acceptance sentence (aligned — judgment call 7); B1 §2.5 (exact replacement); B5 §1.5 + §1 phase 1 (consequential) |
| OB-4 | BLOCKING | ✅ | §4.3 (`LOCATION` row → `location_key` + light states carried; the after-table `{demand_id, light_state}` reference note, exact text); B-T8 (location + light state "under its location demand"); B5 §2.2 (the per-(demand, light state) two-way check). §2.1's `location` row needed no edit — the fixed §4.3 now matches it |
| OB-5 | SHOULD | ✅ | §2.4 (exact sentence, adjusted for B-5's cut — judgment call 3: **B-1..B-4 = 0080–0083 (B1), B-6 = 0084 (B5)**); §11 prerequisites (tail at `0070` (`9757d42`); "from 0080"); B1 §0 (re-audit table +v0.4 row) + §1 (Expected column 0080–0083); B5 §0 (B-6 = 0084) |
| OB-6 | SHOULD | ✅ | §3.1 (exact replacement: one intake idempotency transaction; `create_v3_season_in(tx, principal, intake_ref)`, B2-extracted from `create_v3_season`'s inner `action` `S/core/v3_tracks.py:1046-1084`, no behaviour change); §9 `submit_v3_intake` row ("(via `create_v3_season_in`, B2)"); B1 §7 row + §8 row ("`create_v3_season_in` (extracted in B2, OB-6)") |
| OB-7 | SHOULD | ✅ | §11 B2/B3/B5 rows (+ activates `IDEA → PROPOSED` / `LOCKED → BIBLE` / `BIBLE → PLANNED` in `AVAILABLE_PLANNING_EDGES`); §3.2 (exact edge note after `advance_planning(IDEA → PROPOSED)`, gate edges stay `advance_planning_for_decision` `:852`) |
| OB-8 | SHOULD | ✅ (confirms CD7) | §5.3 Approve (exact replacement of "Step 4 starts when phase C's handler is registered" → the conditional `cast_v3.enter_casting` enqueue with queue/track/work-id/semantic-key); B-T9 (+ the registered-stub case); B1 §8 row 5 ("**5** the CD7 `cast_v3.enter_casting` INSERT when registered (LO-6)"); B5 §3.1 step 5 + §8 Approve row + §9 Approve row |
| OB-9 | SHOULD | ✅ | Header "Depends on" (A1 v1.4, A2 v1.5, A3 v1.3; A4, A5, A6a, A6b, A6c design notes; code at `9757d42`); anchor sweep `runtime.py:245/:259 → :412`, `jobs.py:676 → :1066` (spec §2.4 D5 + §7.1; B1 §5/§8; B5 §0 facts + §1/§9); §5.1 ("a new `Settings` field (`S/config.py:43`)"). The B1-build re-verification of remaining anchors is recorded in Build readiness below |
| OB-10 | SHOULD | ✅ | B-T1 (exact parenthetical: contract modules byte-identical to `9757d42` via `git diff --exit-code`, regenerated artifacts byte-identical); B-T2 (condensed — judgment call 4); B1 §9's B-T1/B-T2 restatement |
| OB-11 | SHOULD | ✅ | B-T9 (exact fault-injection list: after the `episodes` INSERTs, after the budget attach (`create_v3_episodes_in`), after the `v3_episode_story_bindings` INSERTs, after the CD7 enqueue; the unchanged-counts/OPEN-activation/unchanged-revisions oracle) |
| OB-12 | CUT — **(a)** | ✅ | §8 rewritten (seam stays; the flow → **B7 with F11**: `create_extension`, authorization PB-8/PB5-4, builder + pinned authorities PB-9, extension-aware branch PB-7, B-T11, `reopen_v3_gate`'s extension scope); §0; §2 Identity; §5.3 Approve (branch cut); §6.2 (reinterpretations tagged B7); §9; §11 B5 (season branch only; gate B-T7..B-T10); B-T11 struck; §14 R-3.7; SPEC-v3 §15 (B7 beside F11); B5 title/§0/§2.1/§3.1/§5/§8/§9/§10 + §11–§14 tags; B1 §5 D3-adjacent, §7/§8 rows, §9 prepared-clauses row, OQ-6 |
| OB-13 | CUT — **(a)** | ✅ | §4.2 (one entry: the `TIER`-targeted STORY LOCK Revise; V3R-4 refusals kept); §2.4 D3 (struck, number retired — judgment call 5); standing rule (edit_tier clause dropped); §9 row cut; §10 (tab-3 controls invoke the Revise); §11 B5; B-T9 clause → B-T10 ("a tier Revise whose demotion would drop a voice or identity demand is refused and the decision rolls back"); B1 §5 D3 + standing rule + §7/§8 rows; B5 §6/§8/§9/§10 |
| OB-14 | CUT — **(a)** | ✅ | §3.1 (fresh idea = new `submit_v3_intake` = new season); §3.2 ("every Revise completion retains `PROPOSED`"); §3.3 Reject (exact re-entry text); §2 Identity + generation-round paragraph (round = generation round, never resets); §2 record table row; §9 row cut; §11 B2 (`reopen_v3_gate` only); B-T3 (replacement clauses dropped, `reopen_v3_gate` clauses kept, + the new-season clause); B1 §6 round rows + §7/§8 rows + §2.4 advance points + OQ-3 |
| OB-15 | CUT — **(b) KEEP** | ✅ (no change) | The LLM episode critic stays as specced: §5.1 step (4), §7.3's episode-critic prompt, B-T6's default-off/toggled-on clause, O-B5 — only OB-9's anchor fix touches step (4) |
| OB-16 | OPERATOR — **(a)** | ✅ | B-T5 (restricted role + negative controls + forbidden tables asserted empty through the fixture connection; the statement-capture clause dropped; "a forbidden read … raises and fails the planning job — which B-T5 already observes as '20 and 30 episodes planned'"); §11 B4 row (re-pointed — judgment call 8) |
| OB-17 | SHOULD | ✅ | §2.1 `recap_plan` (exact replacement: `{beat_id, line_ids[]}` from episode n−1's pack, `recap_source` triple, Σ estimate ≤ 10_000, empty for episode 1, §6.1 refuses unknown beat/line); B-T7 (+ "a recap entry naming a beat absent from episode n−1 is CRITICAL") |

### Folded-in cross-phase requests

| Request | From | Applied | Sections changed |
|---------|------|---------|------------------|
| **OF-3** — B's numbering refuses episode numbers ≥ 9000 | C, E, F v0.5 reports; DECISIONS "Cross-phase follow-ups" | ✅ | §2.2 (new limits row: 1–8999, builder refuses ≥ 9000; B7's extension numbering keeps the refusal) |
| **CD7** — one `cast_v3.enter_casting` enqueue in the STORY LOCK Approve transaction | C v0.5 report #1 | ✅ (confirmed by OB-8) | §5.3, B-T9, B1 §8, B5 §3.1/§8/§9 |
| **ED2** — recap reader order, predecessor pack text per locale, keyed by `line_ids` | E v0.5 report #6 | ✅ (confirmed by OB-17) | §2.1 `recap_plan` (the `{beat_id, line_ids[]}` shape + `recap_source` is the key E reads) |

G's v0.5 report asks nothing of B.

## Judgment calls

1. **OB-2(a):** the exact replacement fragment ends at "…serialise on the guard.", so the inherited
   V2-mirror list that followed the old colon now reads "Its record rules: `PRIMARY KEY …`" — two
   words added for grammar, no rule changed.
2. **OB-4:** B-T8's location clause was reworded minimally to "location + light state (under its
   location demand)" to carry the finding's oracle sentence ("listed under its location demand").
3. **OB-5 meets OB-12:** the finding's "B-5/B-6 = 0084–0085 (B5)" cannot stand with B-5 cut, so the
   block reads **B-1..B-4 = 0080–0083 (B1), B-6 = 0084 (B5)** with B-5 named as B7's (B5 §0
   matches). The ruling wins over the finding's literal numbers.
4. **OB-10:** B-T2's parenthesis was condensed to "(byte-identical to `9757d42` and the regenerated
   artifacts, as B-T1)" — the finding's full parenthetical was written for B-T1 and B-T2 already
   defers to B-T1.
5. **OB-13:** D3 is struck and marked cut (phase-C precedent: "struck and marked deferred") instead
   of silently deleted, and the D-numbers are **not** renumbered — D4/D5 are referenced across the
   spec and notes. B1 §5's register row got the same treatment.
6. **OB-14:** the generation-round paragraph's "across intakes" clauses were re-pointed at the
   post-pilot replacement path (the reset no longer exists to defend against), and B-T3's PB5-3
   exercise went with the replacement route it tested through.
7. **OB-3:** §7.3's closing acceptance sentence ("every `FrozenLlmCall` … references a
   registry-registered prompt") restated the same clause OB-3 replaces in B-T6, so it was aligned
   with the new `prompt_ref` oracle; the finding named §7.4/B-T6/B1 §2.5 directly.
8. **OB-16:** §11 B4's "(C-M16, strengthened PB-15)" was re-pointed to "(C-M16; OB-16's lighter
   oracle…)" — leaving "strengthened PB-15" would contradict the ruled B-T5. §18's historical
   "PB-15 strengthens B-T5" row stays (it records v0.5).
9. **LOCK-ORDER:** besides the §3 guard row and the change-log row (whose cell extends the required
   label "Phase B v0.7: OB-1/OB-2 rows" with the row's content), the title line and the header's
   acceptance paragraph were bumped to v1.4.1 so the file's version stays coherent with its change
   log. OB-1's pinned chain uses only existing §2 ranks (#2a/#2b → #4 → #5, L2 leaf last) — no rank
   row was added, as the brief anticipated.
10. **B5's extension-era text:** the ruling names B5 §5 and the handler's extension branch;
    paragraphs in §1/§2.1/§3.1/§11/§12/§13/§14 that describe extension-scope behaviour of kept
    mechanisms were tagged "(B7, post-pilot — OB-12)" instead of deleted, and §5 says B7 re-enters
    the v0.3 text (git history) — this keeps every accepted B5-2/B5-4/B5-7/B5R2 design available
    for B7 and every §5.x reference resolvable. Same tagging in B1's OQ-6.
11. **B1 §7's closing D5 paragraph** now points at phase-B §2.4 D5/§7.1's pinned text instead of
    restating the superseded ordering (OB-1's replacement lives in the spec; the note cites it).
12. **Historical finding maps (§17–§19) were not rewritten:** they record what v0.4–v0.6 did, when
    B-T11, `edit_tier` and `replace_v3_intake` existed; §20 records this round's cuts against them.

## Deferrals (spec §20, "Deferred after the pilot")

| Deferred item | Owning package |
|---------------|----------------|
| Season-extension flow: `create_extension`, the immutable extension authorization (PB-8, PB5-4), the extension builder + pinned authorities (PB-9), the extension-aware STORY LOCK branch (PB-7), migration B-5, §6.2's extension reinterpretations, B-T11, `reopen_v3_gate`'s extension scope | **B7**, built with F11 (OB-12) |
| `replace_v3_intake` + the `intake.replaced` event (D6), the displayed-round reset, its PB5-1 guards, B-T3's replacement clauses | **B7** (OB-14) |
| The standalone `edit_tier` command (D3): supersede/reopen sequence, its B-T9 case | **B7** (OB-13; tier edits stay available via the `TIER`-targeted Revise) |

SPEC-v3 §15's post-pilot paragraph now records B7 beside F11 (its item (3)).

## Cross-phase requests (changes a finding asks of another phase — NOT edited here)

1. **C (via OB-4):** C creates one `LOCATION_MASTER` per **listed light state** of a
   `location_key`'s demand — the scene reference is `{demand_id, light_state}`. C's spec already
   keys on this reading (`phase-C-spec.md` `loc:<location_demand_id>:<light_state>`), so no C edit
   is requested; B-T8's oracle and B5 §2.2 now match it.
2. **C (via OB-8/CD7):** C registers the `cast_v3.enter_casting` job type (its own CD7 register
   row); B's Approve enqueues it **only when registered** — C's own route remains the trigger
   before C ships. C-T3's both-orders case is C's.
3. **E (via OB-17/ED2):** E's recap selection reads `recap_plan`'s `{beat_id, line_ids[]}` against
   episode n−1's pack recorded as `recap_source` — ED2's reader order is unchanged; E's per-locale
   line text keys on `line_ids` as it already specced.
4. **B1 build (OB-2c, OB-9):** register `v3_story_documents`, `v3_episode_story_bindings` and the
   B-2 generation-round rows in `tests/lock_tracer.py` as **guarded by L27** (not LEAF, not
   unregistered; `v3_llm_prompts` unguarded — standalone short transaction), and re-verify the
   remaining code anchors at `9757d42`.
5. **LOCK-ORDER:** the §3 guard row landed in this job (v1.4.1) — no further lock-order ask remains
   open from this review.
6. **Mission Control (for the orchestrator at accept):** cards for B7's three deferred items above
   ride the master §15 deferral record; no new card is filed by this docs-only job.

## Build readiness

Phase B builds **B1 → B2 → B3 → B4 → B5 → B6**, one package at a time (`make check` + V1
`make pilot` green at every gate; B6 needs A5). **B's migration range (OB-5): B-1..B-4 = 0080–0083
(B1), B-6 = 0084 (B5)** — the next free block after the Phase A tail `0070` at `9757d42`, re-audited
at each build (0036 and 0040 are taken; B-5 is cut with the extension branch and is B7's). A B1
builder must know that the spec now pins: **(1)** the D5 completion mechanism (OB-1) — B2 adds the
`CompletedInTransaction(job_id)` runtime outcome (no `_finish`, `runtime.py:412`) and
`JobService.finish_in(tx, job_id, *, worker_id, outcome, now)` (the `_lock` → `_holds_lease` →
`_apply_finish` sequence inside the caller's transaction, as `finish_with_operation` `:1133` does),
with the v1.4 chain #2a (→#2b) → fence → #4-only-if-advancing → #5-via-`finish_in` (FOR UPDATE
first, never `lease_guard` SHARE first) → documents → join read → advance/open → enqueue → L2 leaf
last; **(2)** `StoryV3Store` takes no advisory lock and no document-row FOR UPDATE — rows are
L27-guarded, and the B1 build registers the three new tables in the lock tracer as L27-guarded
(OB-2); **(3)** the prompt pin lives on the **step input** (`prompt_ref = {prompt_id, version,
text_sha256}`), never inside A0's frozen call (OB-3) — B-T6 re-renders and compares byte-for-byte;
**(4)** the plain planning edges are B's to activate: B2 `IDEA → PROPOSED`, B3 `LOCKED → BIBLE`,
B5 `BIBLE → PLANNED` (`AVAILABLE_PLANNING_EDGES`, `S/core/v3_tracks.py:84`; OB-7); **(5)** B2
extracts `create_v3_season_in` from `create_v3_season`'s inner action (`:1046-1084`) with no
behaviour change (OB-6); **(6)** STORY LOCK Approve enqueues `cast_v3.enter_casting` only when the
type is registered (CD7/OB-8); **(7)** pack/episode numbering refuses `episode_number ≥ 9000`
(OF-3); **(8)** B-T1/B-T2's no-drift oracle is byte-identity against `9757d42`
(`git diff --exit-code` over the three contract modules + regenerated artifacts), not `ast.dump`
fixtures (OB-10); **(9)** B-T5 runs the OB-16(a) mechanism — restricted role + negative controls +
fixture-connection emptiness, no statement capture; **(10)** the B1 build re-verifies the remaining
code anchors at `9757d42` (OB-9). The spec's §9 command table is down to `submit_v3_intake` and
`reopen_v3_gate`; tier edits, intake replacement and the extension flow are B7's, after the pilot.

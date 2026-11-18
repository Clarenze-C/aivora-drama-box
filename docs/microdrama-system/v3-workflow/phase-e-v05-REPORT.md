PHASE E v0.5: DONE

# Phase E spec v0.5 — Opus review + operator rulings applied (report)

Job: docs-only, 18 Nov 2026. Inputs: `opus-review-phase-E.md` (top line `OPUS REVIEW E: DONE`;
verdict SOUND WITH FIXES; BLOCKING 4 · SHOULD 6 · CUT 2 · OPERATOR 2 — OE-9 is SHOULD with an
operator-ruled optional cut) and `DECISIONS.md` "Opus spec reviews: scope cuts and decisions
(operator, 18 Nov)". Files changed: `phase-E-spec.md` (v0.4 → v0.5) and `SPEC-v3.md` (one §4.7
end-card edit — the only SPEC-v3 edit DECISIONS names for E). Nothing else touched; nothing
committed.

**Counts: 13 findings applied, 0 skipped** (OE-1…OE-13, incl. all four CUT/OPERATOR rulings taken
as recommended: OE-5 (a), OE-11 (a), OE-12 (a), OE-13 (a); OE-9's SHOULD fix applied without the
optional pre-approval cut, exactly as ruled).

## Findings

| ID | Severity | Applied | Sections changed |
|----|----------|---------|------------------|
| OE-1 | BLOCKING | ✅ | New §10.1 "Transactions and lock ranks" with the finding's four transactions (item (4), `sfx_fill`, marked deferred inline — see judgment call 1); E-T1 appends the enforce-mode tracer zero-violation assertion |
| OE-2 | BLOCKING | ✅ | §9: the N-1 scheduler sentence replaced with the `w07-v3-edit` selector text (E-owned, INTENTS kind, fenced enqueues; D owns RENDERING→EDITING; E owns EDITING→DRAFTING in §10.1 (3)); §2.1 gains **ED7**; §13 prerequisites; E-T10 (`EDITING→DRAFTING` pinned; once-per-content-revision pickup; V1/carrier never selected) |
| OE-3 | BLOCKING | ✅ | §2: `AssemblyOutcomeV3` row replaced (assembly digest = layout hash + mix digest + caption/SRT + burn + tool recipes; installed atomically by `edit_v3.assemble`) and the **`DerivativeOutcomeV3`** row added (derivative digest; installed atomically by `edit_v3.variants_and_hooks`); §1.15 + §3: derivative recipes removed from the assembly digest ("complete outcome digest" → "assembly digest" throughout); §9 readiness requires both outcomes; E-T2 adds the hook-window-only change assertion; E-T7's readiness inventory blocks on a missing outcome |
| OE-4 | BLOCKING | ✅ | §5 Normalise: the pinned `alimiter` (4× oversampled, −1.5 dBFS ceiling, fixed attack/release, parameters in the tool recipe + config digest) with the recorded-gain-reduction rule and the three typed failure conditions; §1.6 reworded to the gain+limiter stage; §2 `LoudnessReportV3` records limiter parameters + max gain reduction; §19.6 rationale replaced; E-T5 adds the PLR-17 dB fixture and the gain-reduction-bound failure |
| OE-5 | OPERATOR (a) | ✅ | §1.8 rewritten to the date-free card (`NEXT_EPISODE` + "ติดตามตอนต่อไป" + follow prompt / `CONFIRMED_CONTINUATION` / `FINALE_FOLLOW`); air times only in F's metadata CTA; calendar→CTA edge dropped (§1.13, E-T10) and calendar fence dropped (§1.14, §10 Fence/Job identity); §0 item 3, §2 (`EditSessionV3` row loses `calendar_revision`; `CtaResolutionV3` row date-free), §6, §9, §12, §13 (E5), §19.5, E-T6 updated; **SPEC-v3 §4.7's end-card wording amended** (the DECISIONS-named edit) |
| OE-6 | SHOULD | ✅ | §9 rebuild contract appends the rewind rule (A3 §6.1 `AWAITING_REVIEW→DRAFTING`, then `DRAFTING→EDITING`, one `rewind_for_amendment` per edge; re-close through §10.1 (3); F's step-8 artifacts in F's closure); E-T10 asserts the two-edge rewind and re-close |
| OE-7 | SHOULD | ✅ | E-T7's oracle replaced with the shot-*k* form (no D render job / `sfx_fill` job / provider op for shots ≠ *k*; same `source_asset_id`/sha/in-out per untouched entry; exactly one new `FULL_EPISODE` version; cue-sheet versions unchanged; hooks outside the window reuse their `DerivativeOutcomeV3`); §9's Revise bullet reworded to match |
| OE-8 | SHOULD | ✅ | §2 `E-2` row: "reservations/charges ownership for `step_07`" replaced with "`budget/policy.py`: `edit` owns **no** category (`check_queue_may_reserve` refuses every category for `edit`)"; §1.14 carries the same rule. The `sfx_fill` half (§7 gap-fill append + E-T9 sentence) is **moot** per the OE-11 ruling and was not applied |
| OE-9 | SHOULD | ✅ | §11 rewritten as two rows: `propose_mix_change` (draft cue-sheet versions + `amendments` row with closure + `impact_sha256`) and `adjust_mix` Confirm (A4's existing Confirm — no new verb; stale `impact_sha256` refused); §7 and §12 reworded; E-T8 rewritten to propose→Confirm→exactly-one-enqueue. The optional pre-approval cut is **not** taken (ruling) |
| OE-10 | SHOULD | ✅ | §13 prerequisites: E1 and E4 (fixture-only) may start once A0–A6, B and C are accepted; E2, E3, E5 and E7 wait for D's spec to pin ED5 and ED7 |
| OE-11 | CUT (a) | ✅ | §0 item 4, §1.10, §1.14, §1.15, §2 (`SfxCueSheetV3` `unfilled` proposal metadata), §2.1 ED3 (gap-fill half deferred), §7 (pilot rule), §10 (job row struck, waits), §13 (E6 rescoped to "With the diff"; routing critique list drops E6), §14 (**E-T9 dropped** — struck stub, number reserved), §17 (R-7.4); new §13 "Deferred after the pilot" owns the return path |
| OE-12 | CUT (a) | ✅ | §4: overlapping utterances merge into one cue (union window, `\n`-joined lines in speaker order, cue id `<ns>:<line_a>+<line_b>`), no contract change; **ED6 dropped** (noted under §2.1's standing rule); §13 E3 no longer modifies `S/contracts/media.py`; E-T4 asserts the merged cue per locale and unchanged validation |
| OE-13 | OPERATOR (a) | ✅ | Kept as specified — no section changed (§1.7, §9, §18 stand); the P1-throughput revisit is recorded in §13 "Deferred after the pilot" |

## Judgment calls (findings without exact text, or where a ruling changed the text)

1. **OE-1 × OE-11:** §10.1's transaction (4) (`sfx_fill` via C's media lane, 6a → 6c → 7a → 7b,
   PN8) is kept as written but marked **deferred after the pilot** — the ruling drops the job from
   this phase, changing the finding's text (reported per task rule 2). The "no E transaction takes
   a 6b advisory" sentence stands.
2. **OE-1's E-T1 range:** the finding says "across E-T2..E-T10"; written as "E-T2–E-T8 and E-T10"
   because E-T9 is dropped the same day (OE-11).
3. **OE-2's N-1 replacement:** the replaced sentence is the wrong scheduler claim only — the
   following clause ("`edit_readiness` is re-evaluated whenever an E job completes, and again when
   Gate 2 packages the episode…") is still true and kept. The fresh selector text also names the
   carrier exclusion (`release_carrier IS NULL`) — that is **OF-3's E half** from DECISIONS' 18 Nov
   cross-phase follow-ups, applied while authoring the selection rule so the spec cannot contradict
   the ruling; E-T10's "never selected" assertion gains "and a carrier" for the same reason.
4. **OE-2 header/§13 ripples:** the chain line and §13 now cite `phase-F-spec.md` **v0.5** (F's
   v0.5 job landed today); stale F line-number cites inside sentences I edited were dropped rather
   than re-verified.
5. **OE-4 ripples:** §1.6 (named as a location, given no exact text) was reworded to the
   measured-gain + pinned-limiter stage and the §19.6 rationale; §5's old trailing true-peak
   sentence was superseded by the finding's failure rule; the Recovery bullet's ceiling sentence
   now names the gain-reduction bound (default 6 dB) as the honest ceiling; E-T5's old
   "peak-clamping case" wording was folded into the new high-crest/bound fixtures ("never silently
   limited" → "limiting recorded, never silent").
6. **OE-5 ripples:** `edit.cta_unresolved` is re-anchored from "missing calendar" to "an
   unresolvable kind (e.g. continuation demanded without an extension decision record)"; the
   "refuses to promise an extension without a decision record" rule and the not-operator-editable
   note stand; `CtaResolutionV3`'s identity is the kind + resolved-copy hash + asset refs (no
   calendar revision), and the "never a promise of an unapproved extension" guard is unchanged.
7. **OE-7's `sfx_fill` mention:** kept verbatim inside the oracle — vacuously true in the pilot,
   correct when the job returns post-pilot.
8. **OE-9 naming:** the finding names no event for the proposal leg; `edit.mix_proposed` chosen
   (`edit.mix_adjusted` stays on the Confirm row).
9. **OE-11 conventions:** E-T9 is kept as a struck stub (F's OF-14/OF-15 pattern) so E-T10–E-T12
   cross-references hold; §13's routing list drops E6 from the critiqued notes ("E1/E2/E7"); the
   offline-fakes sentence drops the SFX-route fake with the job; the deferred table names a
   provisional post-pilot package **E9** and the operator's Mission Control card
   ("`sfx_fill` after P1") — the card itself is the orchestrator's to file (this job is docs-only).
10. **OE-12 scope:** §4's caption-contract paragraph now states the *no-change* rule positively
    (merged cues never overlap ⇒ existing validators serve V3; V1/V2 untouched); §2's seam marking
    keeps `captions.py` = Modify (window source + merge rule) and E3 explicitly says
    `S/contracts/media.py` is **not** modified.
11. **SPEC-v3 scope:** DECISIONS names exactly one SPEC-v3 edit for E (§4.7's end-card wording,
    OE-5) — no §15 deferral row was named (unlike OF-15 for F), so none was added; the `sfx_fill`
    deferral lives in E §13 + the card. SPEC §4.7's "Season library plus per-episode gaps" SFX
    line is left untouched for the same reason.
12. **Version cites:** the precedence line still lists accepted specs (A0/A/B/C); F v0.5 is cited
    where its prerequisite relationship matters but is not yet an "accepted phase spec".

## Deferrals ("Deferred after the pilot", §13)

| Deferred item | Owning package |
|---|---|
| Per-episode paid SFX gap fills — `edit_v3.sfx_fill` (SPEC §10.5 unit discipline, the `step_07`/EPISODE reservation on C's `media` lane, ED3's gap-fill half, E-T9, E6's money critique, the `WAITING_BUDGET` wait); pilot records `unfilled` proposal metadata instead | a post-pilot E package (provisionally **E9**); the Mission Control card "`sfx_fill` after P1" tracks it |
| Recap-binding throughput — stays as specified (OE-13 (a)); revisit the binding with P1 throughput data | post-pilot review (data-driven; no package until the data says so) |

Not a deferral: ED6 (overlap-tolerant cues) is **dropped and replaced** by the merge rule (OE-12),
recorded under §2.1's standing rule.

## Cross-phase requests (changes a finding asks of another phase — NOT edited here)

1. **D** (spec pending): pin **ED7** — D owns RENDERING→EDITING at step-6 closure (OE-2; also
   DECISIONS "Cross-phase follow-ups").
2. **D** (spec pending): pin **ED5** — binding evidence + the line-addressable observation
   contract; it gates E2/E3/E5/E7 starts (OE-10 sharpens, E §13 prerequisites).
3. **F**: §8.2's closure owns the step-8 artifacts of an episode rewound by OE-6's rewind rule
   (no F edit requested — F §8.2 already carries the closure).
4. **F**: air times live only in F's metadata CTA (OE-5 (a)); F's reschedule/N11 path already
   covers re-dating — E never re-renders for a reschedule. F's `rebuild_dated` CTA-media edge into
   E is gone with the calendar→CTA edge.
5. **C** (review 22 Nov): ED3's library manifest shape (O-E4) is still requested before E6; C's
   `media`-lane ownership extension for the SFX category (OE-8's deferred half) moves with
   `sfx_fill` to the post-pilot package.
6. **B** (review 22 Nov): ED2 unchanged (reader order, predecessor pack text, per-locale line
   text); B numbering must refuse ≥9000 (OF-3, already on the B/C review list — E's selector
   excludes carriers on its side).
7. **LOCK-ORDER (orchestrator):** record E's tables/transactions (§10.1) as LOCK-ORDER §3 rows
   before the E1 note is accepted (mirrors OF-2's ask for F; E applies v1.3 ranks as written).
8. **Mission Control (orchestrator):** file the card "`sfx_fill` after P1" (OE-11) and note the
   OE-13 P1-throughput revisit — this job wrote docs only.

## Verification

- Every cross-reference touched was re-resolved: §10.1 (new), §13 "Deferred after the pilot" (new
  subsection), ED1–ED5 + **ED7** (ED6 dropped with a note under the standing rule), E-T1–E-T12
  (E-T9 a struck stub — numbering stable), `AssemblyOutcomeV3`/`DerivativeOutcomeV3`, `w07-v3-edit`,
  `propose_mix_change`/Confirm, O-E1–O-E6, R-7.1–R-7.7 and R-12.8 trace rows, and the header finding map. Grep
  sweeps for "ED6", "calendar", "`edit_v3.sfx_fill`", "`adjust_mix`", "complete outcome digest",
  "E-T9", "NEXT_AIR_TIME" show no dangling uses outside deferral/drop notes.
- Markdown tables re-checked after the row changes (documents table 7 records; crossings 6 rows;
  jobs 3 + 1 struck; commands 3; packages E1–E8; tests E-T1–E-T12 with E-T9 struck).
- `git diff` on `SPEC-v3.md` is exactly the one §4.7 end-card edit DECISIONS names; `phase-E-spec.md`
  is the only other modified file.
- No code, tests, migrations, `rm` or stash; nothing committed (the orchestrator commits on
  accept).

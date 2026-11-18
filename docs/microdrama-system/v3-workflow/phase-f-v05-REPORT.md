PHASE F v0.5: DONE

# Phase F spec v0.5 — Opus review + operator rulings applied (report)

Job: docs-only, 18 Nov 2026. Inputs: `opus-review-phase-F.md` (verdict SOUND WITH FIXES;
BLOCKING 5 · SHOULD 8 · CUT 3 · OPERATOR 1) and `DECISIONS.md` "Opus spec reviews: scope cuts and
decisions (operator, 18 Nov)". Files changed: `phase-F-spec.md` (v0.4 → v0.5) and `SPEC-v3.md`
(one §15 ledger note — the edit DECISIONS names). Nothing else touched; nothing committed.

**Counts: 17 findings applied, 0 skipped** (OF-1…OF-17, incl. all four CUT/OPERATOR rulings
taken as recommended: OF-14 (a), OF-15 (a), OF-16 (a), OF-17 (a)).

## Findings

| ID | Severity | Applied | Sections changed |
|----|----------|---------|------------------|
| OF-1 | BLOCKING | ✅ | §7.1 (discovery para: MISSED past `air + release_begin_grace_seconds`; blocker-clearing scoped to the closed begin window), §7.1.2 (exact "begin window" replacement text, incl. the non-scheduling-destination deferral on `PolicyDenied`), §7.3 (retry fenced past grace, not past air), §7.4 (precedence text + MISSED row re-derived past grace; UNVERIFIED-PAST-AIR keeps `air`), F-T4 (append: air−600 s defer / air+60 s begin / grace+1 fence) |
| OF-2 | BLOCKING | ✅ | New §7.6 "Lock order" with the finding's text (one deviation, below); §1.13 and §7.1/§7.1.2 lock-order citations → "the §7.6 sequence (LOCK-ORDER v1.3)"; F-T2, F-T9, F-T10 each append "run under the enforce-mode tracer with zero F-attributed violations" |
| OF-3 | BLOCKING | ✅ | §5 (a)+(b) replaced with the exact "Carrier pinning (PF5-2)" text (release_carrier column, ⇔ ≥9000 trigger, teaser 9000, correctives 9001+, no tracks/account, enumeration exclusions, real episode_number, `md_gate2_manifest_binding` V3 branch, loader lookup); §2 F-4 row (adds `episodes.release_carrier` DDL + the real-number cell, logical-0 dropped); §2.2 FD7 (a)+(b) (register pointer to §5's pinned text); F-T6 (append: check_violation cases + story-episode count) |
| OF-4 | BLOCKING | ✅ | §7.1 new check 7 "dated-content currency" (exact text; `DATED_CONTENT_STALE` → HELD pre-air; metadata-delta re-approval installs via binding refresh or `rebind_release_slot`); §8.1 step 5 append (`requires_reapproval` on `RescheduleImpactV3`); §2 RescheduleImpactV3 row records the list; §1.13 "six" → "seven admission checks"; F-T4's injected list gains the check; F-T9 append (ep-4 move refuses ep 3; re-approval admits; unchanged instants stay admissible) |
| OF-5 | BLOCKING | ✅ | §1.4, §8.1 step 3, §8.5 row 4: "in SCHEDULED" → "in SCHEDULED **or HELD with no begun operation** (operation/linkage evidence, §7.4)" (exact text); §8.1 intro + §2 RescheduleImpactV3 effects match (judgment call); F-T9 append (never-begun HELD past air → MISSED; reschedule updates in place; retry re-SCHEDULES inside the new window; one row) |
| OF-6 | SHOULD | ✅ | §2.2 FD3 delta replaced (values already exist; no gate values added; only delta = the trigger's V3 branch); §5 (c) reworded per the finding; §13 F1 row: "`GateType` values (FD3)," deleted |
| OF-7 | SHOULD | ✅ | §6.2 appends "Stored track writers (A §3)" (exact text, with the COMPLETE→RELEASING/`decide_extension` clause marked F11-deferred per OF-16); "(derived)" → stored with writer; F-T7 append |
| OF-8 | SHOULD | ✅ | §8.2 appends the exact "**Mechanism:**" text (`md_platform_posts_immutable_v3()`, `md.v3_rebind` transaction-local setting, F-T11/F-T9 pins) — kept per OF-17 (a) |
| OF-9 | SHOULD | ✅ | §15 O-F1 → "RULED 14 Nov 2026 (§1.9): (d) now, (a) per destination after T032. Closed."; §13 F5 gate → "Blocked until E is accepted (E §2.1 ED4)"; "conditional on the O-8 ruling" → "the YouTube leg (O-8 ruled)" in §13 F5 and F-T6; §13 prereqs E-paragraph replaced with the ED4 text; §5 "The cut" appends the loudness clause; F-T6 appends the loudness blocker; §0 item 7 + §16 R-8.2 row updated to the ruled status |
| OF-10 | SHOULD | ✅ | §1.15 step-keys sentence replaced with A2's settled keys; header Conventions migration-tail text replaced (0034 tail, A3 takes 0035) |
| OF-11 | SHOULD | ✅ | §6.2 condition 6 (`forecast_gate_blockers` empty; `FORECAST_OVER_CAP`); F-T2 append; §11's LAUNCH-condition list gains "forecast" |
| OF-12 | SHOULD | ✅ | §10 last paragraph: `expected_calendar_revision` is an F payload field checked by F's handlers (§7.1.2 barrier; `rebuild_dated`), mismatch ⇒ `CANCELLED` (`STALE_CALENDAR`), never retried; A3's fence unchanged |
| OF-13 | SHOULD | ✅ | §14 preamble append (scheduler `now`, single ticks, no sleeps); F-T4 comparator replacement; F-T8 committed-table oracle append |
| OF-14 | CUT (a) | ✅ | §1.14 "F adds no lane" with the ruled lane assignment (submit/poll/reconcile/`deliver_captions` → `publication`; `teaser_cut`/`rebuild_dated` → `production`); §2 F-8 row dropped (with a drop note); §2.2 FD2 row dropped; §10 lane column updated; Conventions + §13 F1 + F-T1 → migrations F-1…F-6 |
| OF-15 | CUT (a) | ✅ | §2 F-7 row dropped (note kept); §8.3 becomes a deferral stub (screen still lists inaccurate CTAs; operator corrects by hand; design preserved in git history); §5 (e) + §2.2 FD7 (e) marked deferred (carriers 9001+); §1.13 published-row remedy = policy edits only; §8.2 invariant remedy reworded; §11 reschedule-screen text; §12 `decide_corrective_post` removed and `release.corrective_proposed` dropped from `propose_reschedule`; §13 F7 row; §15 O-F5 marked deferred; §17 security row; F-T9 N11 assertion → hand-correction listing; §0 item 4; SPEC-v3 §15 records the deferral |
| OF-16 | CUT (a) | ✅ | §8.4 rewritten: carry-forward/equivalence stays in F, the flow (screen, modes, `ExtensionDecisionV3`, `decide_extension`, extension dispatch/completion, changed cast) → F11; §0 item 5; §1.6, §6.1, §6.2, §7.1 check 3 extension-approval mentions marked deferred; §2 ExtensionDecisionV3 document row removed (note); §8.5 row 5 rescoped to any appending revision; §11 extension screen removed; §12 `decide_extension` removed; §13 F8 row rescoped; §16 R-3.7 → F11 and V3-AT-31 → deferred; F-T10 extension clause → carry-forward-via-reschedule (extension race to F11); §14 F-T10 header → V3-AT-30 |
| OF-17 | OPERATOR (a) | ✅ | `rebind_release_slot` kept; no removal anywhere; OF-8's mechanism supplies the trigger (§8.2); §13 "Deferred after the pilot" records the ruling |

## Judgment calls (findings without exact text, or where a ruling changed the text)

1. **OF-1 phrasing adaptations.** The literal phrases varied ("once the air instant passes",
   "a blocker clearing after the air instant", "whose instant passed"); each was given the
   smallest rewrite carrying the new `air + release_begin_grace_seconds` boundary. The
   re-enforcement sentences in §7.1/§7.4 renamed "dispatch window" → "begin window" to match
   §7.1.2's replacement text. Discovery's admission window `(now, now + lead]` is untouched (a
   past-air identity is still never *discovered*; only fencing/MISSED moved).
2. **OF-2, one deviation:** §7.6's table list keeps `corrective_posts` but annotates it as
   joining with the deferred corrective package — the OF-15 ruling removes that table from this
   phase, changing the finding's text (reported per task rule 2).
3. **OF-3 placement.** The pinned Carrier-pinning text is applied **verbatim at §5 (a)+(b)**;
   FD7's (a)+(b) carries a compressed register pointer instead of a second full copy, to avoid
   two divergent copies of the same DDL. F-4's row gains the `release_carrier` DDL because the
   pinned text assigns it to F-4.
4. **OF-4 ripple:** §1.13's "six admission checks" → "seven"; F-T4's injected-check list gains
   "dated-content stale — check 7" so the test enumeration matches §7.1.
5. **OF-5 ripple:** the same HELD-with-no-begun-operation bucket was written into the two
   parallel per-slot-effect descriptions (§2 `RescheduleImpactV3` row, §8.1 intro) so the impact
   screen matches apply step 3.
6. **OF-7 direction:** "(derived)" became "(stored; writer below)" with the writers block
   immediately following (the finding's "writer above" assumed an end-of-section append).
7. **OF-9 ripple:** §0 item 7 and §16's R-8.2 row updated to the ruled O-8 status for
   consistency with O-F1's new RULED text.
8. **OF-10 ripple:** the conventions sentence still counting `.scratch/a0d-gate/`'s 0026–0027
   was trimmed to match the new tail fact.
9. **OF-14 ripple:** §1.14's "F's queues go through A's four-point checklist" reworded to "F's
   jobs run on the existing lanes"; the §2 drop note states the F-1…F-6 range (Conventions and
   F-T1 updated to match).
10. **OF-15 stub:** §8.3 kept as a numbered deferral stub (not deleted) so every §8.4/§8.5
    cross-reference stays valid; §12 keeps one struck-through row marking both deferred commands.
11. **OF-16 rescoping:** §8.5 row 5 and F-T10's extension clause were rescoped to what stays
    testable in the pilot (carry-forward via a reschedule revision); the extension race itself
    moves to F11 with the flow.
12. **SPEC-v3 §15 note:** DECISIONS explicitly names the §15 ledger edit for OF-15 only; the
    same note also records OF-16's V3-AT-31 → F11 move because that ruling re-homes a §15.1
    test. If the orchestrator prefers §15.1's phase-F row itself annotated, that is a one-line
    follow-up (listed below).

## Deferrals ("Deferred after the pilot", §13)

| Deferred item | Owning package |
|---|---|
| N11 corrective community post — F-7 (`corrective_posts`), §8.3, carriers 9001+, `decide_corrective_post` + its events, F-T9's N11 assertions, O-F5 | a post-pilot corrective package (unnumbered); recorded in SPEC-v3 §15 |
| Season-extension flow — decision screen + viewership windows, `CONTINUED`/`RESUMED` modes, `ExtensionDecisionV3`, `decide_extension`, extension-identity allocation/dispatch/completion, the COMPLETE→RELEASING stored-track edge, V3-AT-31 + its F-T10 assertions, R-3.7 | **F11** (post-pilot) |

Kept in F despite the cuts: the carry-forward/equivalence rule (reschedule uses it), the §8.5
amendment fences (V3-AT-30), and `rebind_release_slot` (OF-17 (a), with OF-8's mechanism).

## Cross-phase requests (changes a finding asks of another phase — NOT edited here)

1. **B** (review 22 Nov): builder/extension numbering must refuse episode numbers ≥ 9000
   (OF-3; also DECISIONS "Cross-phase follow-ups").
2. **C** (review 22 Nov): work selection excludes carriers (`release_carrier IS NULL`) (OF-3).
3. **D** (spec pending): work selection excludes carriers (OF-3).
4. **E** (v0.5 job): work selection excludes carriers (OF-3); F consumes E §2.1 ED4's pinned
   inputs and the `ebur128`/`LoudnessReportV3` loudness seam (OF-9) — no E edit is requested by
   F beyond what E v0.5 already does.
5. **LOCK-ORDER (orchestrator):** record F's tables/transactions as LOCK-ORDER v1.4 §3 rows
   before the F1 note is accepted (OF-2, §7.6).
6. **A/A1:** if A1's release-track edge map lacks COMPLETE→RELEASING, F11 registers it as a
   crossing (OF-7, deferred with the extension flow).
7. **SPEC-v3 (orchestrator, optional):** §15.1's phase-F row still lists V3-AT-31, whose
   ownership moved to F11 (the §15 deferral note records this); annotate the row if desired.
   The §4.7 end-card wording change is E v0.5's job, not F's.

## Verification

- Every cross-reference touched was re-resolved: §7.6 (new), §8.3/§8.4/§8.5 (kept numbered),
  §13 "Deferred after the pilot" (new subsection), F-1…F-6, FD1/FD3…FD7 (FD2 dropped), V3-AT-30,
  check 7, R-3.7/R-8.2, O-F1/O-F5. Grep sweeps for "A §6 lock order", "F-1..F-8", "FD2",
  "`release` lane", "N11", "decide_extension", "ExtensionDecisionV3" confirm no dangling uses
  outside deferral notes.
- Markdown tables re-checked (no broken rows) after the row drops and rewrites.
- No code, tests, migrations, `rm` or stash; nothing committed (the orchestrator commits on
  accept).

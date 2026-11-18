PHASE G v0.5: DONE

# Phase G spec v0.5 — application report (Opus review + operator rulings, 18 Nov 2026)

Job: apply `opus-review-phase-G.md` (verdict SOUND WITH FIXES; OG-1…OG-17) to `phase-G-spec.md` v0.4,
with the operator's rulings in `DECISIONS.md` §"Opus spec reviews: scope cuts and decisions" (every
recommended option: OG-9 (b), OG-10 (b), OG-11 (b), OG-14 (a), OG-15 (a)). Result: **v0.5 DRAFT**,
status header updated with the required sentence and an ID → section finding map. Files changed:
`phase-G-spec.md` and (one ruled edit) `SPEC-v3.md` §16.3. No other file touched; nothing committed.

Counts: **17 findings applied, 0 skipped** (12 BLOCKING/SHOULD with exact text or minimal edits;
OG-14 applies through OG-3 and adds no separate edit).

## Findings

| ID | Severity / ruling | Status | Sections changed |
|---|---|---|---|
| OG-1 | BLOCKING | Applied | §2.2 GD4 row (full replacement: launch-free probe **built by G2**, `GET /v1/quota`, 60 s rate bound, `Settings.llm_quota_fresh_s` default 900 s, optional `ai-route --quota-probe`); §4 one-source paragraph (probe, not A0 extension); §4 route-pause bullet → **Dispatch enforcement (A0 §5.7 extension, built in G2)** with `LlmDeferred("QUOTA_UNREADABLE", 600 s)` / `LlmDeferred("PACE_WEEK", clamp(...))`; §11 G1 (register GD1–GD5, no A0-side note) and G2 (GD4 gateway probe + dispatch enforcement); G-T2(h) (probe's launch-free read) |
| OG-2 | BLOCKING | Applied | G-T2(b): job `retry_at` = now + clamp(week_reset − now, 60 s, 6 h); unclamped reset preserved in `llm_invocation_attempts.retry_at_ms` and carried as the alert's `retry_at` |
| OG-3 | BLOCKING (+ OG-14 (a)) | Applied | §7.2 ordering-rule paragraph and item 1 replaced by "**Calibration is the reduced cast's initial batch (master §11 P0)**" (1)–(3), "G adds no image-lane admission code"; new §2.2 **GD5** row (C-side O-C4 exception, C3 builds it); G-T6's PG5-3 clause → provisional-quote scope (re-roll/generate-next refused typed, C's O-C4 BLOCKED); O-G3 reworded to the initial-batch scope; §11 G6 (guards removed); §15 risk row replaced; §16 alternative row rewritten |
| OG-4 | BLOCKING | Applied | §4 Home surface: banner **not dismissable** (`alert_dismissals` has no episode key — a dismissal would hide every later episode); G-T2(i): no dismissal control; a second pause episode after recovery renders again |
| OG-5 | BLOCKING | Applied | §4 predicate `llm_route_paused()` (route-global); GD2 payload → `scope: 'route:dramabox-llm'` (no season, no track), one event per route pause episode; GD2's `track='production'` sentence → "Per-job waits keep A's per-job shape and their own track; the scope event names the route only". The signature occurred only in §4 (see judgment calls) |
| OG-6 | BLOCKING | Applied | GD1: probe called **before** the transaction (no HTTP inside a tx), `scheduler_firings` marker committed, appends **only on an edge** (rising: `ops.llm_route_paused` + GD2's `track.wait_started`; falling: `ops.llm_route_resumed`); GD3: the two edge events + payload schema registered in A6a's registry; §4 alert bullet rewritten to the edge choreography ("edge record(s)", episode = `ops.llm_route_paused` → next `ops.llm_route_resumed`, latest edge is the state after restart); G-T2(e) edge records; §11 G2; §15 reconstruction risk row; §16 event-log row |
| OG-7 | SHOULD | Applied | §2 (after the standing rule): the **Lock order** paragraph — `v3_ops_documents` as a LOCK-ORDER §4 leaf family, G transaction order, the `g.quota_pause` tick order, G1 note adds the rows to LOCK-ORDER §4 + tracer registry; referenced from §11 G1 |
| OG-8 | SHOULD (PG-4 re-ruled) | Applied | §1 decision 4: **one chokepoint** — A2's `reserve()` refuses typed `PILOT_UNAUTHORIZED` in the pilot profile without a current recorded authorization (plan hash, quote hash, deadline; plain read, no lock); §7.1 and §11 G6 reworded to the chokepoint (G6 modifies A2 territory); G-T6: "tested at `reserve()`, plus a structural test that every paid `provider_ops.begin` in the pilot profile carries a `reservation_id`" |
| OG-9 | CUT — (b) | Applied | Omitted-intent seed dropped from §5.1 (steps 1, 3), §5.2 (bullet removed) and G-T3; §5.4 real recovery is **runbook-only**: fence + reconcile, restored deployment **boots with every per-provider switch off** (§3.1) and the operator re-enables after recording the reconcile in `RestoreProofV3`; G-T3 asserts the restored composition starts with all switches off and submits nothing; §11 G3 and O-G2 aligned |
| OG-10 | CUT — (b) | Applied | §5.5 nightly control proof: restore + manifest closure (§3.3) + migration head + app health/login **only**; starts no worker, scheduler or sender (no transport to fake); resume stays the unclean-world proof's job (G3 gate, pre-live, on change); the zero-real-transport paragraph replaced; G-T3's last clause replaced; activation's freshness rule unchanged; §11 G3 and O-G2 aligned |
| OG-11 | CUT — (b) | Applied | `LiveClaimV3`, `record_live_claim` and `pilot.claim_recorded` removed from §2 (documents table → **three types**, §2.1a, §2.1b), §10, GD3, §11 G1/G7, G-T1 (three G types), G-T7 (held-destination clause); §7.6 retitled "deferred past the default pilot" (PG-11 discipline preserved as the deferred semantics); §7.0, §7.5 (claims section states "no destination claimed; publication not in the default pilot (§7.0)"), the LIVE row, §15 T032 row, O-G9 and §16 aligned; listed in §13 "Deferred after the pilot" |
| OG-12 | SHOULD | Applied | §2.1b: retained object bytes as **hash-bound copies outside git** under `/root/AIVORA/media/drama-box/pilot/<pilot_season_id>/` (restic set); committed manifest lists key, size, sha256; object bytes never committed |
| OG-13 | SHOULD | Applied | §11 first sentence → per-package prerequisites (G1 — A1 0028–0031; G2 — A0 + A6a/A6b; G3 — A6 + F1; G4/G5 — A–F + D; G6 — A2 + C3; G7 — C3 + ARISA-side adoption) |
| OG-14 | OPERATOR — (a) | Applied (via OG-3) | Confirms OG-3's widened scope; O-G3 and §7.2 carry it. No separate edit exists to make |
| OG-15 | OPERATOR — (a) | Applied | §7.0, §7.4, §9 and the LIVE row: **G closes when AT-17 passes** (pilots done, report signed, cost and quota measured); master §16.3's throughput row recorded **UNMEASURED** at pilot close and becomes a **Mission Control card read from the first two production weeks**; O-G9 and two §15 risk rows aligned; **SPEC-v3 §16.3** throughput row amended (the one SPEC-v3 edit the rulings name for G) |
| OG-16 | SHOULD | Applied | G-T6 report clause → golden oracle: the generator's output over `X/fixtures/pilot_report/` matches `PILOT-REPORT.golden.md` byte for byte; the golden contains the eight master-§11 headings in order; §11 G6 builds the dataset + golden |
| OG-17 | SHOULD | Applied | §3.1 Worker CPU discipline → one templated `dramabox-worker@.service` (instance = queue set per A3 §5.1) plus scheduler and sender units, each `CPUQuota=45%`; G-T5(f) → `systemd-analyze verify` passes on each unit and each declares `CPUQuota=45%` |

## Judgment calls (edits beyond a finding's exact replacement text)

1. **OG-1 — §4 "One source" paragraph:** "G instead registers an **A0 extension (GD4)**…" became "G
   instead builds **GD4's launch-free quota probe**" and "the extension's freshness policy" became
   "the probe's freshness policy (`Settings.llm_quota_fresh_s`, default 900 s)". Leaving the old
   wording would contradict the new GD4 row ("G2 builds both sides; no A0-side request").
2. **OG-1 — §11 G1:** the parenthetical "GD4's A0-side request note itself ships with G2" became
   "GD1–GD5; the lock-order rows of §2 added to LOCK-ORDER §4 and the tracer registry — OG-7" (the
   request note no longer exists; GD5 now exists).
3. **OG-1 — §11 G2 builds:** lists the dispatch-enforcement extension and the gateway probe
   explicitly, and its Create list now names the edge-record writer and the gateway quota probe
   (the finding changes G2's scope, so the package row must say so).
4. **OG-3 — §7.2 list numbering:** old items 2–4 keep their numbers (the list now starts at 2) so
   the new ordering rule's "(item 2)" and the critical path's "(item 2)/(item 3)" references resolve
   unchanged. Renumbering would have broken the finding's own exact text.
5. **OG-3 — critical-path paragraph:** reworded to "the initial cast batch (which is the
   calibration)" and "Planning (item 2) and the voices (item 3)" (the old text pointed at the
   deleted item 1 and a separate calibration batch).
6. **OG-3 — O-G3:** beyond the ruled one-phrase swap, "valid only for the calibration workload,
   never for cast generation or episodes" became GD5's scope ("valid only for the pilot season's
   initial-batch `cast_v3.generate` jobs — never for a re-roll, generate-next or later episodes").
   The phrase swap alone would have left O-G3 self-contradictory: calibration now **is** cast
   generation.
7. **OG-3 — §15/§16 rows:** the "calibration guards mis-lift or stick" risk row was replaced by a
   provisional-quote-scope risk owned by the C3 builder (the guards no longer exist), and §16's
   alternative row now records the initial-batch choice with the v0.4 guard design as the rejected
   alternative (the old row described the withdrawn design as the choice).
8. **OG-3/OG-9/OG-10 — §2.1b/G3/O-G2 wording:** "the calibration results" → "the initial-batch
   calibration results"; "fence-and-reconcile dry exercise" dropped from G3; the nightly-proof
   mentions in G3 and O-G2 say "restore + verify only".
9. **OG-4/OG-5/OG-6 — §4 alert bullet:** rewritten around GD1's new choreography (probe before the
   tx, edge-only appends). "No recovery event exists or is needed" became "no recovery **bot alert**
   exists or is needed" — `ops.llm_route_resumed` now exists, but as an ops edge record (GD3), not a
   bot event, which is what the A §8.4 sentence was about. GD1's trailing "episode memory" clause was
   kept, re-anchored to the edges.
10. **OG-5 — occurrence sites:** `llm_route_paused(season)` appears only in §4; decision 6 and §16
    carry no signature to replace. The route-global ruling reaches those locations through GD2's
    payload (no season, no track) and §4's predicate edit.
11. **OG-6 — §15/§16/§11 G2:** the episode-reconstruction risk row, the event-log alternative row
    and G2's "evaluation audit records" phrase were updated to edge-record semantics (the finding's
    exact-text mandate covers §4 and G-T2(e); these three repeat the old semantics).
12. **OG-8 — §7.1 and §11 G6:** the "not runner-only" parenthetical and G6's builds cell reworded to
    the `reserve()` chokepoint; G6's Create/Modify now reads "**Create**; the `reserve()` chokepoint
    modifies A2 territory".
13. **OG-11 — deferral ripples:** decision 10, §2.1a's "Claims and closure" line, §2.1b's
    authoritative-store bullet, §7.0, §7.5 (two places, including "what §7.6's **deferred**
    `QUALIFIED` will require"), G-T7's held-destination clause, §15's T032 row, O-G9 and §16's
    "four types" → "three" were adjusted so no text still assumes claims exist in this phase.
14. **OG-15 — §15/O-G9:** the two UNMEASURED-related risk rows and O-G9 append the Mission Control
    card rule (close criterion + card reading).
15. **OG-16 — §11 G6:** the package row adds the committed dataset `X/fixtures/pilot_report/` and
    its golden (the golden assertion is untestable without them).

## Deferrals (new §13 subsection "Deferred after the pilot", same convention as E and F)

| Deferred item | Owning package |
|---|---|
| `LiveClaimV3`, `record_live_claim`, `pilot.claim_recorded`, G-T7's held-destination assertion (OG-11 (b)) | the **O-G9 extension or the first production LAUNCH** — a post-pilot G package, unnumbered (the extension's approved plan assigns it). Until then the report's claims section states "no destination claimed; publication not in the default pilot (§7.0)" |
| Master §16.3's throughput row (OG-15 (a)) | recorded **UNMEASURED** at pilot close; a **Mission Control card** reads it from the first two production weeks. Recorded in SPEC-v3 §16.3 |

Unlike OF-15 (where the operator explicitly assigned a SPEC-v3 §15 ledger row), the G rulings name
SPEC-v3 only for OG-15's §16.3 row, so no §15 ledger paragraph was added for OG-11.

## Cross-phase requests (changes a finding asks of another phase or system — none edited here)

1. **Phase C / C3 (GD5):** register and build the O-C4 provisional-price exception as a C-side
   register entry, scoped to the pilot season's initial-batch `cast_v3.generate` jobs; a re-roll or
   generate-next before the measured checkpoint refuses typed (O-C4 BLOCKED). Already recorded in
   `DECISIONS.md` §"Cross-phase follow-ups".
2. **Phase A / A6a (unbuilt):** GD2's scope-level `track.wait_started` payload variant (route scope,
   no season/track) and the two ops edge events (`ops.llm_route_paused`/`ops.llm_route_resumed` with
   GD3's payload schema) are registered in A6a's event registry; GD2 stays an A-side register entry
   that A's owner admits (OG-5/OG-6).
3. **A2 territory (built by G6, not by A2):** `reserve()` gains the pilot-profile
   `PILOT_UNAUTHORIZED` refusal (OG-8) — a G-side modification flagged in G6's Create/Modify.
4. **claude-configs (not a phase):** if ai-route lacks a machine-readable launch-free quota read, G2
   adds `ai-route --quota-probe dramabox-llm` (A0 §3.5 result format; operator-installed) (OG-1).
5. **LOCK-ORDER (workspace doc):** the G1 note adds the `v3_ops_documents` leaf-family rows and the
   `g.quota_pause` tick order to LOCK-ORDER §4 and to the tracer registry (OG-7).
6. **Mission Control:** a card reads master §16.3's throughput row from the first two production
   weeks (OG-15) — for the orchestrator to file at accept; not a spec edit.
7. **A3 §5.1 (referenced, unchanged):** OG-17's templated `dramabox-worker@.service` takes its
   instance = queue set from A3 §5.1.

## Verification

- Every stale phrase swept: no remaining "evaluation audit", "omitted-intent", "A0-side request
  note", "dismissable", `track='production'`, `llm_route_paused(season)`, "four (document) types",
  "calibration guards", "credential-free nightly", "fake-world" or four-path
  "comparison-harness" enforcement outside the status header's v0.3→v0.4 history (provenance,
  kept per the E/F convention).
- Cross-references checked: §7.2 items 2–4 keep their numbers (the "(item 2)"/"(item 3)" references
  resolve); GD1–GD5 all defined in §2.2; G-T2 still (a)–(i); §10 has four commands matching GD3's
  `pilot.*` family; §13's deferral subsection referenced from decision 10 and §7.6; the §14 heading
  is not duplicated; the crossings-table rows are well-formed (GD2's extra pipe is the escaped `\|`
  in the payload, the document's convention).
- SPEC-v3's uncommitted diff carries exactly two hunks: the E v0.5 job's §4.7 CTA edit (pre-existing)
  and this job's §16.3 throughput row.
- Not run (docs-only job): `make check`. No commits made.

# Phase G: live qualification — production composition, composed restore, all-gate composition, the LIVE pilot (v0.5 DRAFT)

Status: **v0.5 DRAFT**, 18 Nov 2026, GLM. v0.4 → v0.5: **Opus review applied (`opus-review-phase-G.md`)
with the operator's 18 Nov rulings; no further Codex round (round budget)** ([DECISIONS.md](DECISIONS.md),
"Opus spec reviews: scope cuts and decisions"). Every BLOCKING and SHOULD finding (OG-1…OG-8, OG-12,
OG-13, OG-16, OG-17) is applied with its replacement text; every CUT and OPERATOR finding is applied per
the chosen option — **OG-9 (b), OG-10 (b), OG-11 (b), OG-14 (a), OG-15 (a)**, every recommended option.
SPEC-v3 changes only where the rulings name it: §16.3's throughput row (OG-15). Finding map (ID →
section changed): OG-1 → §2.2 GD4, §4 (one-source paragraph, dispatch-enforcement bullet), §11 G1/G2,
G-T2(h); OG-2 → G-T2(b); OG-3 → §7.2 (ordering rule; item 1 withdrawn), §2.2 GD5 (new), O-G3, §11 G6,
G-T6, §15, §16; OG-4 → §4 (Home surface), G-T2(i); OG-5 → §4 (predicate), §2.2 GD2; OG-6 → §2.2
GD1/GD3, §4 (the alert), G-T2(e), §11 G2, §15, §16; OG-7 → §2 (lock order); OG-8 → §1 decision 4,
§7.1, §11 G6, G-T6; OG-9 → §5.1 (steps 1, 3), §5.2, §5.4, G-T3, §11 G3, O-G2; OG-10 → §5.5, G-T3,
§11 G3, O-G2; OG-11 → §1 decision 10, §2, §7.0, §7.5, §7.6, §10, §11 G1/G7, G-T1, G-T7, the LIVE row,
§13 ("Deferred after the pilot", new), §15, §16, O-G9; OG-12 → §2.1b; OG-13 → §11 (prerequisites);
OG-14 → confirms OG-3's widened scope (no separate edit); OG-15 → §7.0, §7.4, §9, the LIVE row, O-G9,
§15, and SPEC-v3 §16.3; OG-16 → G-T6, §11 G6; OG-17 → §3.1, G-T5(f).
v0.3 → v0.4 applies the Codex round-2
recritique ([codex-phase-g-recritique.md](codex-phase-g-recritique.md), verdict REWORK — 11 findings
closed at v0.3; PG5-1/PG5-3 BLOCKING, PG5-2 SHOULD-FIX, each folded per its Replacement paragraph)
per the rulings in [phase-g-recritique-rulings.md](phase-g-recritique-rulings.md) — **all 3 ACCEPTED**:
the §4 pause predicate now derives from GD4's latest evidence, so a fresh on-pace observation clears
it while the old `PACE_WEEK` deferral rows stay non-terminal (PG5-1); the §5.1 restore test
additionally exercises an effect whose intent is absent from the snapshot, through the §5.4
fence-and-reconcile procedure (PG5-2); the §7.2 calibration workload is admission-distinguished, so
the image switch can serve it without releasing queued cast work (PG5-3). v0.2 → v0.3 applies the
Codex round-1 critique ([codex-phase-g-critique.md](codex-phase-g-critique.md), verdict REWORK —
PG-1…PG-14) per the rulings in [phase-g-critique-rulings.md](phase-g-critique-rulings.md) — **all
ACCEPTED**, each finding integrated individually per its Replacement paragraphs (PG-1's LIVE-pilot
LAUNCH reachability first). v0.1 → v0.2 applied the Goldfish rulings
([phase-g-goldfish-rulings.md](phase-g-goldfish-rulings.md) — all 61 ACCEPTED: the 19 Majors per each
one's Fix direction in
[phase-g-review/consolidated_review_report.md](phase-g-review/consolidated_review_report.md), the 42
nits as mechanical sweeps). Round-3 verification follows under the standing waiver (per the round-2
rulings file above). Binding
inputs: `SPEC-v3.md` v0.4.6 (§3.1, §3.3, §9.4, §10.1–§10.6, §11, §12.5→§10.6, §15.1–§15.2, §16.1–§16.3),
`DECISIONS.md` (the T031 lineage rows incl. the $8 envelope conventions, 12 Nov; the Dramabox Bot rows,
11 Nov), [phase-A0-spec.md](phase-A0-spec.md) v0.4, [phase-A-spec.md](phase-A-spec.md) v0.3,
[A1-design-note.md](A1-design-note.md) v1.4, accepted **B v0.6**
([phase-b-recritique-rulings.md](phase-b-recritique-rulings.md)), **C v0.4.1** (round-3
APPROVE-WITH-CHANGES + PC6-1; [phase-c-recritique-rulings.md](phase-c-recritique-rulings.md)), **E
v0.4** ([phase-e-recritique-rulings.md](phase-e-recritique-rulings.md)) and
[phase-F-spec.md](phase-F-spec.md) v0.4 ([phase-f-recritique-rulings.md](phase-f-recritique-rulings.md))
— all four applied by GLM this weekend and all four carry the family's pending Opus re-check Mon (F's
header flags it; B, C and E state the same), and the T031
run-readiness spec v0.3 ([../T031-run-readiness-spec.md](../T031-run-readiness-spec.md), cited "T031-R5"):
G's LIVE pilot inherits its authorization, metering, verification and admission discipline. **No phase-D
spec exists at this draft** (verified 14 Nov; the weekend runbook's draft queue is C, F, E, G, D —
[WEEKEND-GLM-RUNBOOK.md](WEEKEND-GLM-RUNBOOK.md) Q7, D last): every
D-dependent obligation is stated as a prerequisite that D's spec pins when it lands (E's ED5 pattern).
Precedence: `DECISIONS.md` > `REQUIREMENTS.md` > SPEC-v3 v0.4.6 > accepted phase specs > this draft;
conflicts are open questions (§14), never silent. Code facts cite today's tree (`feat/microdrama-m0-m4`)
as `FM §n` ([g-factmap.md](g-factmap.md)) or `file:line`; unverifiable claims are `UNVERIFIED`. Path
shorthand `S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(the C/E/F convention); the staging drill is `microdrama/deployment/staging/drill.sh`, cited `drill.sh`
after this first use. Migration numbers here are symbolic `G-1…`; real numbers are allocated in the G1
note after re-auditing the tail (main ends at 0025, 0026 is unallocated, the A-line — the A0/A/A1/A2/A3/
A6 specs and notes — takes 0027–0035 and B starts at 0036; full bounds from
[phase-B-spec.md](phase-B-spec.md):213, beside FM §7 gap 13). **Applied migration bytes are never
edited.**

**Reference conventions.** "master" always means `SPEC-v3.md` v0.4.6, and a reference to it is always
written "master §n" — a bare "§n" is this document's own section. "Home" is the operator dashboard's
home page (master §3.3: waits, blocked, quota waits, today's releases, budget state), fed by A1's
`track_waits` view and alert machinery. "V1 `make pilot`" is the pre-V3 pilot suite target in
`microdrama/Makefile` (the family's regression gate); a "populated V1+V2+V3 database" is one migrated
through the full line with representative rows in each era's tables (the F-T1/G-T1 fixture).

**G owns** (SPEC-v3.md:884, :936): V3-AT-14, V3-AT-17 (LIVE), V3-AT-32, **V3-AT-34**, the **live half** of
V3-AT-28 (C §0 owns the offline half), and LIVE master §16.3; R-11.1, R-12.10, R-12.11, R-12.13
(REQUIREMENTS.md:169, 189–190; R-12.13's preamble row, :24–27).

---

## 0. Scope

**Problem.** After A0–F, every phase is accepted offline and nothing is live: staging serves
`OFFLINE_MOCK` only (`microdrama/evidence/T046.md:7-9`, FM §7 gap 4); the production composition is A6c's
skeleton with no qualified providers; no composed restore proves DB + objects resume without duplicate
effects (FM §1; FM §7 gap 5); no test crosses all six gates (FM §2); `dramabox-llm` exists only in unmerged
worktrees with no production pause wiring (FM §3); the pilot profile, `PILOT-REPORT.md` and every non-LLM quota
surface are absent (FM §4); throughput has no live measurement path beyond F's offline counters
(F §9; FM §6).

**Phase G builds the qualification layer, not new pipeline machinery:**

1. **Production composition completion (master §10.6; R-12.10, R-12.11):** per-provider live switches,
   qualifications, fail-closed startup, worker CPU discipline, domain activation (R-11.1).
2. **Off-pace pause + bot alert (V3-AT-14):** what "off pace" reads, the pause, the alert, the
   no-fallback proof.
3. **Composed restore (V3-AT-32):** backup, restore, resume of scheduler/outbox/jobs with no duplicate
   effects; notification ambiguity documented honestly.
4. **All-gate composition test (V3-AT-34):** one season through every gate with all real handlers,
   offline, and what it proves that per-phase tests cannot.
5. **The LIVE pilot (V3-AT-17; master §11, master §16.3; R-12.13):** P0/P1/P2 in an isolated pilot
   profile under the T031 discipline; the `PILOT-REPORT.md` generator and sign-off flow.
6. **Cross-system lock, live half (V3-AT-28's live arm):** the live ARISA/Drama test procedure — G owns
   the procedure, never the lock (C §5 owns the mechanism).
7. **Live throughput measurement (master §9.4/MA11):** reads F-6; G adds no counter.

**Not in G:** any new pipeline phase logic, adapter implementation (C/D/F own adapters; G qualifies and
switches them), the lock mechanism (C3), platform qualification itself (T032), publishing transports (F),
ARISA-side lock adoption (the ARISA owner, coordinated per master §10.2), API/compatible LLM adapters
(O-5, post-pilot), and **any autonomous spend** — every live or paid step stays operator-gated (§7);
G defines scaffolding, never executes money.

---

## 1. Binding decisions

1. **G adds no queue lane, no job type, no `DeferReason`, no `GateType`, no state machine** (master §10.0
   taken to its conclusion: the pilot and the live system run the existing job families through the
   existing compositions). G's additions are records (§2), wiring (§3–§4), procedures and tests (§5–§8).
2. **Records over schema — exactly one migration.** G's durable state is: operational documents in one
   new store (`G-1`, §2); A6c's `provider_qualifications` rows (phase-A §9.2.4) for per-provider
   evidence; existing metering tables (`charges`, `cost_allocations`, `llm_invocations`,
   `quota_observations`, `pod_usage_intervals`, F's `release_throughput_observations`) for everything
   measured. No new quota table: LLM quota is A0's `quota_observations` (master §10.0's intent);
   non-LLM constraints are either money (charges), throughput (pilot documents, §7), or operator
   attestation (Botnoi points — O-11: Botnoi's commercial basis is `OPERATOR_ATTESTED`, DECISIONS 11 Nov,
   master §20 O-11). Rejected: a per-record table family and a second quota table (§16).
3. **The pilot is the flow, not a fixture.** P0–P2 drive one real V3 season per pilot run through the
   real commands and gates, in an **isolated pilot profile** (master §11): a dedicated compose project
   with its own DB and object volumes (the T046 drill's fresh-project pattern,
   `microdrama/deployment/staging/drill.sh:121-141`), running the same composition factory as production
   with per-provider switches enabled one leg at a time. Runtime mode is `PAID_BENCHMARK` for paid legs
   and `CONTROLLED_ACCOUNT_TEST` for live publication legs (`md_runtime_mode`, M/0008:65-95);
   `PRODUCTION` is entered only at domain activation (§3.5), never silently. **Effect-mode leg
   boundaries (PG-13):** the two modes' allowed effects are disjoint and neither is ever widened —
   `PAID_BENCHMARK` permits only paid/cloud effects (public actions denied) and
   `CONTROLLED_ACCOUNT_TEST` only public actions (paid/cloud denied) in both the process-level
   `Settings` bounds (`_MODE_ALLOWS`, `S/config.py:29-34`) and the DB-wide `md_runtime_mode`
   singleton — so paid generation and live bot sends/publication can never coexist in one leg. Every
   mode change is an **explicit operator-authorized leg boundary** with a fixed choreography: stop new
   admission, reconcile active effects, stop affected processes, change database/runtime mode and
   switches, then restart with matching configuration. Live bot sends and publication occur only in a
   public-action-authorized leg.
4. **Every live/paid step is operator-gated by a signed authorization** (T031-R5 §7's convention):
   per-phase authorization documents binding the phase plan hash + quote hash + envelope, signed by the
   operator (the file-byte sha256 is the binding — T031-R5 §3 R5d). **Authorization is enforced at
   every effect admission, not only at the runner (PG-4):** each admission validates the recorded
   operator authorization against the campaign, the phase, the **immutable workload/configuration**
   (the authorized plan's hash — a stale or drifted plan refuses), the **current quote**, the allowed
   effect kind and the **remaining envelope/deadline**; **one chokepoint:** in the pilot profile
   (`Settings.pilot_profile=true`), A2's `reserve()` refuses typed `PILOT_UNAUTHORIZED` unless
   `PilotRunV3` holds a recorded authorization for the reservation's season and step whose plan hash,
   quote hash and deadline are current (a plain read, no lock). Every paid admission path reserves, so
   the guard covers worker, scheduler and retry by construction. LLM legs are gated by A0 §5.7 + the
   runtime mode. **Unresolved effects retain exposure** (an effect with an unknown
   outcome keeps its hold); successor acquisitions require verified shutdown and billing finality
   (T031-R5 §3 R5f); cleanup exceptions remain separately accounted. Envelopes are enforced by A2's
   accounts (hard stop, master §12.3), so exposure can never exceed the operator-approved cap.
5. **Screen/full admission discipline is inherited from T031** (T031-benchmark-packet.md:117, 147-148):
   **P1 is the pilot's screen** (one full episode); **P2 admits only after P1's durable quality PASS**
   (the master-§16.3 thresholds operator-signed) **and verification/billing clear** (the T031-R5 §3 R5f
   per-acquisition pattern: nothing pending, no unresolved effects). A FAIL at screen is terminal for
   the pilot run and routes to the contingency decisions (§7).
6. **"Off pace" reads exactly as A0's admission does** (A0 §3.1/§3.4): the `dramabox-llm` role —
   `dramabox-llm` is the LLM gateway **host service**: a stdlib-only Python service accepting
   invocations over an HTTP API on a Unix socket, running each attempt in its own transient systemd
   unit, operator-installed from tested files as `dramabox-llm-gateway.service` (FM §3) — refuses
   pre-launch with `PACE_WEEK` when the Pro week pace is below `min_week_bp_per_day_left`
   (800 bp/day left; `retry_at` = the week reset), `QUOTA_5H`/`CONCURRENCY` for the window/slot
   (retry at the reset / +5 min), and `QUOTA_UNREADABLE` when quota cannot be read (+10 min — A0
   §3.4; the role's live-merge status is FM §3's). `LlmStep` maps these to deferrals (A0 §5.1); G adds only the
   production-level semantics (§4): **per-window refusals (`QUOTA_5H`/`CONCURRENCY`) defer per job with
   retry times and never raise a scope alert; the two pause causes — an unreadable quota
   (`QUOTA_UNREADABLE`) and a week-exhausted route (`PACE_WEEK`) — each raise one scope-level bot alert
   per pause episode.**
7. **No silent provider switch is structural, not vigilance:** before O-5 the composition has exactly
   one live LLM route (`MICRODRAMA_LLM_ROUTE=subscription`); the API/OpenAI-compatible adapters are
   interface + fakes only (A0 §5.8) and the legacy `LLMProvider` path refuses the subscription route
   (A0 §5.5.6). The AT-14 proof asserts there is nothing to switch to (G-T2 g).
8. **Restore proof is operational, and the proof state is unclean on purpose.** The composed-restore
   drill backs up a world containing in-flight work (a submitted-but-unsettled provider operation, a
   `CLAIMED` notification attempt, a pending scheduler period), restores DB + objects into a fresh
   project, and then resumes scheduler, workers and sender — proving no duplicate effects from the
   unclean state, not from a drained one (the T046 drill drains *before* backup, `drill.sh:110-113`;
   FM §1).
9. **AT-34 uses the normal composition with fake providers and all real handlers** — no test gate
   handlers (`validate_for_production()` refuses them, A1 note §5): the test's point is that the real
   handler registry is complete and mutually consistent. Its run record is a **committed evidence
   artifact** (`microdrama/evidence/`), not a DB row — tests run against ephemeral databases (the
   operational records of §2 are the DB documents).
10. **LIVE qualification is claimed per destination — deferred past the default pilot** (master §16.2;
    OG-11 (b)): `LiveClaimV3` and `record_live_claim` are deferred to the O-G9 extension or the first
    production LAUNCH (§13 "Deferred after the pilot"); the default pilot records no destination claim,
    and the report's claims section states so (§7.6). When claims land, destinations held by T032 stay
    `HELD` and are excluded.
11. **Throughput reads F-6 only** (F §9: "the live measurement is G's"): closed, non-overlapping
    intervals; complete-interval reads; derived rolling aggregates; buffer per F §6.3. G adds no
    counter and no second window definition (FM §6: none exists today, and G keeps it that way).
12. **Heavy runs obey the workspace CPU discipline, unconditionally** (the E §3 composition rule, made
    G's to ship): the all-gates target, the pilot profile's edit/render work and the restore drill run
    under `systemd-run -p CPUQuota=45%`.
13. **R-12.13's "metered API keys, never the team's subscriptions" is superseded for the pilot** by
    V3C-1 (master §1 rule 3: the operator's subscription-first instruction of 11 Nov; REQUIREMENTS
    preamble :26-27 loses on precedence). The full-season provider decision is the operator's after the
    report (O-5) — G's report is the evidence for exactly that decision.
14. **The bot token is rotated before it is ever live.** The token pasted in chat (DECISIONS 11 Nov)
    is never used for a live send: rotation happens **before the pilot's first live bot send** (which,
    per decision 3's leg boundaries, occurs only inside a public-action-authorized leg) and is a hard
    item on the domain-activation checklist (§3.5, re-checked at activation), recorded by reference.

---

## 2. Records (contract package, guardian-owned bump; one symbolic migration `G-1`)

Documents live in one new append-only, versioned, hash-sealed store **`v3_ops_documents`** (`G-1`),
mirroring B/C/E/F's stores (F-1's row is the template): PK `(contract_type, record_id, version)`, one
`current` row per record, hash re-verified on read, `contract_type` allowlist CHECK, standard guards (no
delete, no truncate, integer-only numbers). The merged tree already runs **one physical sealed store
with many types** (`M/0019_v2_contract_documents.sql`): G's three types are a fifth type family in that
pattern, and the G1 note **reuses the existing sealing implementation** rather than reimplementing it
(the family-level consolidation question this deepens is recorded for the master's next revision — §16).
`record_id = uuid5(OPS_V3_NS, "<type>:<key>")`. No other migration; every other G surface is an existing
table or a file (decision 2).

| Migration | Object | Decisive columns / rules |
|---|---|---|
| `G-1` | **`v3_ops_documents`** | the ops document store above; guarded |

**Documents in `v3_ops_documents`:**

| Record | Key | Content |
|---|---|---|
| `PilotRunV3` | `pilot:<pilot_season_id>` | the pilot campaign for one real season — unpacked in §2.1a below |
| `RestoreProofV3` | `restore:<backup_set_id>` | the restore point (DB dump sha256, objects archive sha256, migration head, source runtime mode, timestamp); the procedure run (fresh project id, resume steps performed, proof kind per §5.5); per-check evidence refs (scheduler catch-up, job resume/reconcile, outbox drain, publication dedupe — §5); the honest ambiguity statement (§5.4); verdict |
| `ProductionCompositionV3` | `composition:<config_hash>` | the qualified production composition: the composition configuration hash; per-provider qualification row refs (`provider_qualifications`); the current `RestoreProofV3` ref; scheduler health evidence; the bot token rotation ref; the operator's dated activation authorization; the operator-created DNS record ref; `state` (`QUALIFIED`/`ACTIVATED`) |

### 2.1a `PilotRunV3` unpacked (one attribute group per line)

- **Campaign header:** the pilot profile + runtime mode per leg; envelope refs (the setup-budget
  approval event, episode caps).
- **Phases P0/P1/P2:** each with `state` (`PENDING`/`RUNNING`/`SCREEN_REVIEW`/`PASS`/`FAIL`/`ABORTED`),
  sub-phase (`screen`/`full` where applicable), the authorization refs (document sha256s only), and the
  measured price/throughput landing refs.
- **Claims and closure:** the report reference + its sha256; the master-§16.3 threshold sign-off refs
  (recorded by §10's `confirm_live_thresholds`). No per-destination claim refs: claims are deferred
  past the default pilot (OG-11, §7.6).

### 2.1b Durable-home rule (decision 9 generalized — where each record lives and survives)

Records produced inside **ephemeral profiles** (the pilot DB's `PilotRunV3` landing refs;
`RestoreProofV3`s written from scratch projects; the initial-batch calibration results) are evidence only while their
profile lives, and the drill pattern ends `down -v` (drill.sh:141). Therefore:

- **Every such record must reference committed, sha256-bound file artifacts under
  `microdrama/evidence/pilot/`** — the runner exports a **hash-manifested evidence closure** at every
  phase transition (PG-10): a manifest of sha256s binding the relevant **document history** (every
  version of the `PilotRunV3` phases and landing refs), the **authorizations**, the
  **metering/receipt evidence** (A0/A2/F-6 exports), the **assessments** (quality and exit-check
  records), the **verification records**, and the **retained object bytes as hash-bound copies
  outside git** (under `/root/AIVORA/media/drama-box/pilot/<pilot_season_id>/`, inside the restic
  set). The committed manifest lists each object's key, size and sha256, and object bytes are never
  committed. The closure is **verifiable without the source
  DB/volumes** (manifest + hashes re-checked from the files alone; G-T6 asserts this).
- **The authoritative `v3_ops_documents` for domain activation is the production store**:
  `authorize_domain_activation` (§10) writes there, never into the pilot DB. (LIVE-claim writing is
  deferred with the claims — OG-11, §7.6; when it lands it writes the production store on the same
  rule: a LIVE claim whose evidence dangles after teardown is not a qualification artifact.)
- **Terminal closure, then teardown (PG-10):** the pilot profile is torn down only after an
  **operator-signed terminal closure** — for **PASS, FAIL or ABORTED** alike, so a failed or aborted
  campaign still gets a defined closure procedure (a terminal-closure note recording the final state,
  the evidence-closure manifest sha and the disposition of any unresolved effects); only a *qualifying*
  closure (the PASS path, report signed) supports LIVE. Never `down -v` before the phase-close export
  is committed.
- **Equivalent retention for scratch restore proofs:** `RestoreProofV3`s written from scratch projects
  (the nightly control proofs, §5.5) get the same treatment — their verdict rows are evidence only
  inside the scratch project, so the proof writer exports the same hash-manifested closure (procedure
  record + assertion evidence) to `microdrama/evidence/restore/` before the scratch project is removed.
- **The P0 → production bridge:** the initial batch's measured results feed C's forecast config only
  through the committed export (the config change cites the exported artifact's sha256), never by
  pointing production config at pilot-DB rows.

**Files, not rows:** the all-gate composition run record (`microdrama/evidence/v3-allgates-<date>.md`,
decision 9), the AT-28 live evidence (`microdrama/evidence/at28-live-<date>.md`, §8), the T031-lineage
per-phase pilot evidence (`microdrama/evidence/pilot/`, written by the phase-close export above), and
**`PILOT-REPORT.md`** at
`docs/microdrama-system/v3-workflow/PILOT-REPORT.md` — generated as a DRAFT by the §7.5 generator and
signed by the operator in a commit that records the report's sha256.

### 2.2 G contract crossings (the C-B1 pattern, C §2.2)

| # | Delta | Contract touched | Mechanism |
|---|---|---|---|
| GD1 | Schedule `g.quota_pause` (300 s interval — the schedule catalog's fastest class, `S/scheduling/registry.py:129/:135`; §4 records why a poller at this cadence, and §16 the rejected event-driven alternative) | A6b's schedule registry (phase-A §9.1; F added two entries the same way) | G-owned registration in G2's wiring; each firing calls the GD4 probe **before** opening its transaction (no HTTP inside a transaction). It then commits its `scheduler_firings` marker. **Only when the evaluated value differs from the latest recorded edge** does it append, in that same transaction: on rising, `ops.llm_route_paused` + GD2's `track.wait_started`; on falling, `ops.llm_route_resumed`. The edges are the episode memory §4 reconstructs across ticks and restarts — not a `scheduler_firings` payload: A6b's shape carries period identity and timing only, `A6b-1` |
| GD2 | `track.wait_started` admits a **scope-level, jobless variant** (payload: `scope: 'route:dramabox-llm'` (no season, no track), cause `QUOTA_UNREADABLE` \| `PACE_WEEK`, `retry_at`, `edges: rising`; exactly one event per route pause episode) | A6a's event registry and payload schemas (phase-A §8.4) | requested as an A-side register entry — this row is the note; A's owner admits the payload variant (master §3.3's "quota wait" event at route scope). No new event name; per-job waits keep A's per-job shape and their own track; the scope event names the route only |
| GD3 | The §10 command-event families `pilot.*` (`pilot.authorized`, `pilot.thresholds_confirmed`) and `ops.*` (`ops.domain_activated`, `ops.restore_proven`), plus the pause edge events `ops.llm_route_paused` / `ops.llm_route_resumed`, payload `{route, cause?, retry_at?, probe:{readable, read_at, week_bp_per_day_left?, error?}}`, registered with schemas in A6a's registry | A1 §6's command-event convention; A §8.4's bot-event registry (checked: no overlap — these are not bot events, not schedule/job identifiers, not gate vocabulary) | declared **command-audit appends**: each §10 command appends its events inside its own transaction (A1 §6's exact convention); sink = the transactional event log. The two pause edge events are appended by the GD1 tick on change only, not by a §10 command. Names are G-owned and namespaced clear of A's enforced `track.*`/`gate.*` vocabulary; this row is the registration record |
| GD4 | **Launch-free quota probe, built by G2** (PG-3/PG5-1): `GET /v1/quota` on `dramabox-llm-gateway` runs ai-route's pre-launch admission read for role `dramabox-llm` (A0 §3.4 inputs: 5 h bp, week bp/day-left, both reset times, readability) **without launching**. Rate bound: one upstream read per 60 s; inside the bound it returns the cached result. Response: `{readable, five_h_bp, week_bp_per_day_left, five_h_reset_at, week_reset_at, read_at, error?}`. If ai-route lacks a machine-readable launch-free read, G2 adds `ai-route --quota-probe dramabox-llm` (claude-configs; A0 §3.5 result format; operator-installed). Freshness policy: `Settings.llm_quota_fresh_s` (default 900 s) | A0 §4.2 gateway API (one new GET; `/v1/health` unchanged); A0 §5.7 | **G2 builds both sides; no A0-side request** |
| GD5 | C's O-C4 provisional-price exception, scoped to the initial batch | C §3/O-C4 | requested as a C-side register entry (C3 builds it) |

**Standing rule (C-B1 for G):** any further G identifier crossing an A–F enforced contract joins this
register before the G1 note is accepted.

**Lock order:** `v3_ops_documents` is a LOCK-ORDER §4 leaf family (with its sealing advisories, as
L7/L8 → L32). Every G transaction takes, in order: rank 1 idempotency → (for `record_*` with season
scope) rank 2a → the documents leaf → the L2 outbox leaf last. No ranked lock follows either leaf. The
`g.quota_pause` tick: rank 0 singleton (outside the tx) → `scheduler_firings` insert → L2. The G1 note
adds these rows to LOCK-ORDER §4 and to the tracer registry.

---

## 3. Production composition completion and domain activation (master §10.6; R-11.1, R-12.10, R-12.11)

### 3.1 What "completed" means

A6c (phase-A §9.2) built the skeleton: role selection (`--composition production`), role-specific
startup dependencies, fail-closed exits, `provider_qualifications`, and A0's dispatch-time checks stay.
**G completes it in place — no second composition entry point:**

- **Per-provider completion checks, at startup and dispatch** (the C §5 predicate generalized, master
  §1 rule 5): a provider is live-enabled only when *all* hold — the per-provider switch (default
  **off**), a current `provider_qualifications` row (configuration hash, evidence ref, unexpired), the
  applicable rights/capability records, and (paid kinds) a known price/quote. Any missing piece keeps
  the provider disabled — never zero-priced (C §1.7's rule). **Startup vs dispatch:** a provider
  **enabled in configuration** (switch on) missing any piece refuses **startup**, naming the provider
  and the piece (fail-closed); a switch-off provider is merely disabled (its jobs defer typed — the
  normal pre-qualification state); a piece expiring after startup (e.g. a qualification row) refuses
  **dispatch** typed, as defense in depth. G-T5 asserts the matrix.
  - **LLM:** gateway health OK with the expected policy identity (A0 §5.7), `dramabox-llm` qualified
    per A0 §7's live qualification (`A0-LIVE-REPORT.md` current — A0 §7's prospective report, written
    by that procedure when it runs, not yet on disk at this draft; policy identity matching).
  - **Image:** C's predicate plus the cross-system lock's pinned-inode qualification row on the real
    mount topology (C §5; §8 here).
  - **Render:** the T031 qualification record and `feat/t031-fix3` merged (master §4.6 N36), the
    production native-render adapter (D's contract — prerequisite pinned by D's spec).
  - **SFX / music:** C8's qualified routes and prices (YuE2 = the music-generation library job C8
    qualifies, beside the SFX routes).
  - **Publishing / analytics:** per-destination capability records flipped by T032 evidence (F §7.3);
    T032-held destinations hold slots, never fail them.
- **Worker CPU discipline:** one templated unit `dramabox-worker@.service` (instance = queue set per
  A3 §5.1) plus scheduler and sender units, each with `CPUQuota=45%` (decision 12) — shipped as tested
  files the operator installs (the A0 §4.1 pattern).
- **Mode honesty:** the production composition refuses to start in `OFFLINE_MOCK` (staging is the mock
  composition and stays unchanged, phase-A §9.2.6); the pilot profile runs `PAID_BENCHMARK` /
  `CONTROLLED_ACCOUNT_TEST` per leg (decision 3).

### 3.2 R-12.11's split, stated plainly

R-12.11 ("live providers still to wire and qualify") is *wired* by C (image, SFX, music), D (render, clip
QA), F (publishing), A0 (LLM), T032 (platforms); **G qualifies and switches them**, and owns only the
qualification procedure, the records and the composition-level proof that the switches fail closed. G
builds no adapter (§16 rejects that reading of R-12.11).

### 3.3 Backup coverage (R-12.10)

Provenance rows live in the DB (`asset_lineage`, `rights_registry`, `charges.receipt` — FM §1), so the
backup step (pg_dump of postgres + tar of the object-store volume, drill.sh:115-119) covers them with
the DB. G ships the backup **timer-ready** as **one shared, tested backup entrypoint** (a script + a
systemd timer unit, operator-installed — the A0 §4.1 pattern) that the nightly timer **and** the drill's
step 6 both call — never two backup implementations (§5.5; §16). **The backup manifest binds the two
halves (PG-7):** every backup writes, beside its `RestoreProofV3` point fields, a manifest binding the
DB snapshot (dump sha256) to **its referenced object keys, sizes, hashes and required metadata** —
extraction alone is not object-integrity proof; the manifest is what makes the pair checkable. The rule
that makes a later-written objects archive consistent with the DB snapshot is documented with the
manifest: **object-store bytes are immutable and never deleted or overwritten in place** (published
media immutable — F §1.11; every artifact write is a new key), so an object referenced by the snapshot
cannot have changed beneath a later tar. The **referenced closure** — every object key the snapshot
references present in the archive with matching size and hash — is verified before resume (§5.1
step 3); missing objects, corruption or a mismatched backup set (manifest ≠ dump ≠ archive) fails the
proof (G-T3). The DOMAIN-RUNBOOK.md:33-35 nightly step remains the operator's restic decision — O-G2.

### 3.4 Final qualification

The `ProductionCompositionV3` record is G's **final qualification** artifact: it binds the composition
configuration hash, every enabled provider's qualification row, the scheduler singleton's health
evidence (A6b), and the current `RestoreProofV3`. It is written by the qualification procedure (G5) and
is the input to domain activation.

### 3.5 Domain activation (R-11.1; master §3.1)

`authorize_domain_activation` (an operator command, §10) is refused unless **all** of: a current
`ProductionCompositionV3` (`QUALIFIED`); a proven restore (a `RestoreProofV3` verdict PASS, **of either
§5.5 proof kind**, taken within a config-owned freshness window, default 7 days — master §10.6's "a
proven restore before domain activation"); the scheduler service healthy; **the bot token rotated**
(decision 14) with the rotation recorded by reference; the operator's dated authorization (a DECISIONS
entry or signed file); and the operator-created DNS record referenced (D5: DNS, TLS and deploy are
operator-authorized; the DOMAIN-RUNBOOK stays the deploy procedure). The record flips to `ACTIVATED`;
Traefik/TLS steps remain the runbook's, executed by the operator.

---

## 4. `dramabox-llm` off-pace: pause and alert (V3-AT-14)

**The pause is derived, never stored** (AR-4 — phase-A-spec's architecture-rule appendix: side states
are derived, never stored). **The predicate reads GD4's latest evidence, never the deferral rows
(PG5-1):** `llm_route_paused()` (route-global) is derived from **GD4's latest quota evidence under its
freshness policy and the route's current isolation status** — true while that latest fresh evidence is
unreadable or stale, or reads off-pace, or the route is isolation-failed. **Fresh readable, on-pace
evidence supersedes historical refusals even while their deferred job rows remain non-terminal** —
v0.3's clause (b) (any non-terminal `PACE_WEEK` deferral holds the pause regardless of its
`retry_at`) is withdrawn with the contradiction it created: a latch no fresh observation can clear
contradicts the recovery clause below. **Refusal history, gateway reset times and per-job retry
clamps are preserved separately** — the week reset a `PACE_WEEK` refusal carries (days away) stays
the route-level retry horizon, A0 §5.1's 60 s–6 h clamp keeps governing only per-job `retry_at`
values, and a refusal with a retry time remains, in production effect, a pause for the jobs it defers
(master SPEC-v3.md:665-667 "Persisted refusals carry retry times; an unreadable quota pauses
production / No silent provider fallback") — but it is evidence the predicate weighs, never a latch
it holds.

**One source for enforcement and alert (PG-3/PG5-1, corrected).** A0's stored stream is keyed by
`(invocation_id, attempt)` (§5.6) — observations are *results of invocations*, and A0 §5.7's gate
checks gateway health and policy identity; nothing in A0 today refreshes quota readability without
dispatching model work. v0.2's "the un-pause reader is the gate itself" was therefore wrong in one
direction: with every LLM job deferred, blocking dispatch on the last unreadable result can prevent the
very invocation that would produce a newer one. G instead builds **GD4's launch-free quota probe
(§2.2; built by G2)** with timestamped evidence — a probe that does not dispatch model work, bounds
its own call rate (one upstream read per 60 s), and records what it read and when. **Enforcement and
the alert reader both use the probe's freshness policy** (`Settings.llm_quota_fresh_s`, default
900 s — how recent the timestamped evidence must be to count as readable/on-pace), so they cannot
silently disagree. **Recovery refreshes independently of
model dispatch**: readable, on-pace evidence supersedes prior refusals automatically — no operator
action, no requalification needed for a plain recovery. **Isolation failures still require
requalification** (a policy-identity or gateway mismatch is not a readability blip; the pause holds and
A0 §7's live-qualification path is the exit). **Two clocks stay separate (PG-3):** the gateway's reset
time (what `PACE_WEEK` carries — the week reset, days away) is preserved as the route-level retry
horizon, while A0 §5.1's 60 s–6 h clamp keeps governing per-job `retry_at` values; neither clock is
redefined by the other.

- **Dispatch enforcement (A0 §5.7 extension, built in G2):** before `begin()`, `LlmStep` reads
  `GET /v1/quota` (the same call and policy as the poller). If the result is unreadable or older than
  `llm_quota_fresh_s`, it raises `LlmDeferred("QUOTA_UNREADABLE", 600 s)`. If it is off-pace, it
  raises `LlmDeferred("PACE_WEEK", clamp(week_reset_at − now, 60 s, 6 h))`. No operation row is
  created. Isolation failure keeps A0's `LlmBlocked`. Every LLM-dependent job (B planning, D directing,
  F prefill) therefore defers `WAITING_QUOTA`, and no new LLM dispatch admits until quota is readable
  again. Non-LLM work (render of already-directed shots, edit, publish) continues — waits are
  scope-keyed and never suspend unrelated approved releases (master §2.2).
- **Per-job waits (QUOTA_5H, CONCURRENCY):** existing behaviour (A0 §5.1 deferral with `retry_at`),
  projected `WAITING_QUOTA` through `track_waits` (A1 note §2.4) — no scope alert.
- **The alert — polled, with the choice recorded.** The `g.quota_pause` schedule (GD1) evaluates the
  predicate each tick; each firing calls the GD4 probe **before** opening its transaction (no HTTP
  inside a transaction), then commits its `scheduler_firings` marker, and **only when the evaluated
  value differs from the latest recorded edge** appends, in that same transaction: on rising,
  `ops.llm_route_paused` + GD2's `track.wait_started`; on falling, `ops.llm_route_resumed` (GD3's
  schemas; not a `scheduler_firings` payload: A6b's shape carries period identity and timing only,
  `A6b-1`). The **edge record(s), the firing identity and any rising-edge alert commit atomically** in
  one transaction — a rolled-back evaluation leaves no partial state and cannot half-alert. An
  **episode runs from an `ops.llm_route_paused` to the next `ops.llm_route_resumed`; after a restart
  the latest edge is the state.** On a **rising edge** it emits one scope-level `track.wait_started`
  (GD2) → the Dramabox Bot's quota-wait alert. One alert per pause episode (no per-job spam); **no
  recovery bot alert exists or is needed** (A §8.4 has no wait-ended event and GD2 extends payloads,
  never names — `ops.llm_route_resumed` is an ops edge record, not a bot event) — recovery is visible
  on Home and in the 09:00 summary; the falling edge is itself recorded, so a restart after recovery
  re-opens no episode and re-fires no alert. **Why a poller, not event-driven emission at the dispatch gate:** the
  falling edge has no event source at all, and once every LLM job has deferred, dispatch traffic stops —
  gate-side emission would go silent exactly during the longest pauses; the poller is
  traffic-independent and its evaluation records are the episode memory (§16 records the rejected
  alternative). **Cadence:** 300 s, the catalog's fastest class — alert latency stays far inside the
  freshness policy's recovery horizon (§4, GD4), so nothing faster buys anything.
- **Alert content:** the cause and `retry_at` always; **pace numbers only on a `PACE_WEEK` cause** — an
  unreadable quota has none, and its alert carries the read error instead.
- **Home surface:** the route pause renders as a scope-level banner on Home (master §3.3's "quota
  waits" row), derived from the episode record — never from per-job rows (A1 note: the `track_waits`
  view is built exclusively from `jobs` rows, so the jobless scope pause needs its own reader). The
  banner is **not dismissable**: A1's `alert_dismissals` holds one append-only row per subject with
  no episode key, so a dismissal would hide every later episode. It clears on recovery. G-T2(i)
  asserts it.
- **No fallback:** decision 7 — the proof (G-T2 g) asserts the composition exposes exactly one live LLM
  route and that enabling any API adapter is refused (they are not live-capable before O-5).
- **Pilot pacing input:** pause episodes, counts and window pacing are pilot-report content (N12,
  master §11) — §7.4.

---

## 5. Composed restore (V3-AT-32; master §12.5 → master §10.6)

### 5.1 The procedure (extends the T046 drill; the drill's steps stay)

1. **Seed an unclean world** (test profile): one provider operation `SUBMITTED` (external id unknown to
   the local row), one notification intent with an unfinished `CLAIMED` attempt (crash mid-send), one
   calendar trigger whose period has fired on the source but whose marker is uncommitted, plus ordinary
   settled work. Backup: `pg_dump` + objects tar + **manifest** (drill.sh:115-119, via the shared backup
   entrypoint, §3.3) → the point fields and the manifest of a `RestoreProofV3`. **Then, after the DB
   snapshot (PG-6):** the fake provider **accepts** the submitted operation — an effect accepted after
   the snapshot, whose local identity and receipt are therefore absent on restore. The fake
   provider's external state store lives outside the dump and is **preserved across the restore**, so
   the restored world faces a provider that holds one acceptance against a recovered identity.
2. **Restore** into a fresh compose project (drill.sh:121-141: postgres up, **`psql -v ON_ERROR_STOP=1`
   load of the dump** (drill.sh:127 — the drill restores through psql, not `pg_restore`), app up,
   health + owner login + page-read). **Delta on the drill, new G work:** the drill never restores the
   objects archive (the tar written at drill.sh:118 is not extracted today) — the composed-restore
   extension adds objects extraction into the fresh project's volume, then **verifies the referenced
   closure against the manifest before any resume** (§3.3: every snapshot-referenced key present,
   size and hash matching; a missing object, corruption or a mismatched backup set fails here).
3. **Resume, in order:** the scheduler singleton starts (catch-up fires **at most the latest missed
   period** per trigger — phase-A §9.1.4's A6b bound, a spec bound on today's dedupe semantics, not a
   line of code: `S/scheduling/service.py:21-22` is what makes a missed marker safe); workers start (the
   janitor/reconciler path resolves the in-flight operation via its client token —
   `S/contracts/providers.py:200` "NOT_FOUND = safe to resubmit"; adopt-by-external-id otherwise —
   **including the post-snapshot acceptance of step 1, which reconcile must discover and adopt, never
   resubmit**); the sender re-claims the `CLAIMED` intent (A §8.3's `AMBIGUOUS` path: one retry, flagged
   `possible_duplicate`, then dead letter).
4. **Assert and record:** §5.2's checks; the `RestoreProofV3` verdict (proof kind recorded per §5.5).

### 5.2 What must hold (the AT-32 assertions)

- **Jobs:** the interrupted operation is reconciled, never blindly resubmitted; the fake provider
  records **zero duplicate submits**; a `NOT_FOUND` outcome re-arms exactly once (the existing
  reconcile semantics, FM §1). **Post-snapshot acceptance (PG-6):** the effect the provider accepted
  after the DB snapshot is discovered by reconcile and adopted by its external identity — the
  restored world's blindness to it never becomes a second submission.
- **Objects (PG-7):** the referenced closure of §3.3 holds — every object key the DB snapshot
  references is present in the restored volume with matching size and hash, re-verified from the
  manifest after extraction; injected failure cases (a missing object, a corrupted byte, a manifest
  from a different backup set) each fail the proof. Page/login checks passing with missing or corrupt
  media is exactly the failure this assertion exists to catch.
- **Scheduler:** no duplicated firings or effects across the restore boundary (`scheduler_firings`
  uniqueness; "missing state can never duplicate an effect because the semantic keys dedupe",
  `S/scheduling/service.py:21-22`, `M/0017_schedule_state.sql:2-3`).
- **Outbox/notifications:** delivery is at-least-once with consumer dedupe (`S/core/events.py:8-10`);
  the ambiguous send is retried at most once and flagged (A §8.3).
- **Publication:** no post is duplicated — slot dedupe keys and client tokens survive the dump; a post
  row is never re-created (F §1.11's invariants, restored with the DB).

### 5.3 Why the unclean state is the honest test

`pg_dump` is MVCC-consistent per snapshot but the live system is multi-transaction: a submit committed
and its local persistence not yet written is exactly the crash window the job system is built for
(master §1 hard rule 1). Draining before backup (the drill's step 5) hides that window; the proof
restores *into* it.

### 5.4 What the proof establishes, and what actual recovery adds (PG-6; the AT-32 wording)

The `RestoreProofV3` carries this statement, verified against the run: **the proof establishes
deduplication for recovered identities — the identities present in the dump. Money effects recovered
from the dump are exactly-once (ProviderOperation identity + reconcile-before-resubmit); publication
recovered from the dump is exactly-once (slot identities + adopt-by-external-id); notifications are
at-least-once — a send ambiguous at backup time may be delivered twice after restore, the duplicate
flagged `possible_duplicate` (A §8.3), and a dead-lettered intent is shown on Home.** v0.2's
unconditional "money/publication is exactly-once" claim is withdrawn: the test covers operations whose
intent survived the snapshot; effects **accepted after the snapshot** have no local identity or receipt
on restore, and database uniqueness alone cannot prove them absent. §5.1 therefore seeds the
post-snapshot acceptance of a *recovered identity* (PG-6: reconcile adopts it, never resubmits). No
claim of exactly-once notification is made anywhere (master §19.2 superseded the
v0.1 "exactly once" wording).

**Actual recovery (a real restore from a real backup) is a separate, stricter, runbook-only procedure
(OG-9 (b)):** **fence the former deployment** (it must stop submitting — verified shutdown, not
assumed) and **reconcile external activity since the restore point using the retained provider/gateway
evidence** (provider operation listings, gateway invocation records — the evidence T031-R5 R5f's
billing finality already retains). The restored deployment **boots with every per-provider switch
off** (§3.1: switch-off providers are merely disabled — it submits nothing), and the operator
re-enables them only **after recording the reconcile in `RestoreProofV3`**. The nightly/unclean proofs
justify trust in the machinery; the fence-and-reconcile procedure is what makes a real recovery safe
for effects the DB never saw. This procedure lives in the DOMAIN-RUNBOOK's recovery section
(operator-executed), and the `RestoreProofV3` record links to it.

### 5.5 Proof kinds and cadence (the matrix §3.3/§3.5/O-G2 rest on)

| Proof kind | World | Sender transport | Cadence | What it completes |
|---|---|---|---|---|
| **Unclean-world proof** (§5.1) | the seeded unclean **test-profile** world | fake | at G3's gate, pre-live, and whenever the composition or backup path changes | the full §5.2 assertion set |
| **Nightly control proof** | the production timer's latest backup set — natural state, nothing injected | **none — the proof starts no worker, scheduler or sender (OG-10 (b)), so there is no transport to fake** | nightly, on the timer window's set | a clean restore `RestoreProofV3` PASS — restore + manifest closure (§3.3) + migration head + app health/login only; resume stays the unclean-world proof's job (at G3's gate, pre-live, and on change) |

**The nightly proof restores and verifies only (OG-10 (b)):** it restores the backup set, verifies the
manifest closure (§3.3), the migration head and app health/login, and starts **no worker, scheduler or
sender** — there is no transport to fake. A nightly
proof must never inherit authority to spend or publish. **The source production deployment remains
operationally separate** throughout: the proof runs in its own fresh compose project against a copy
(the backup set), never against production's volumes or credentials, and production keeps running.

Activation (§3.5) accepts the **freshest PASS of either kind** within the freshness window. **One backup
entrypoint** (§3.3): the timer script and the drill's step 6 call the same tested implementation — the
proof validates exactly what production runs; the two never fork (§16).

---

## 6. All-gate composition test (V3-AT-34)

**One season, every gate, all real handlers, fake providers** — a `make v3-allgates` target (not in
every `make check` run: CPU — O-G6) executing an integration suite against real PostgreSQL:

1. **Fixture season:** intake (24 episodes — B's band is 20–30, no fixture shortcut), LOCK approve;
   bible + 24 packs through A0's fake gateway (B's scenario scripts); STORY LOCK approve; picks + votes
   through C's fake image provider; CAST LOCK approve.
2. **Produced subset:** episodes 1–5 + the teaser through D (fake render adapter), E (real ffmpeg on
   small fixtures — the E seam, not a mock), F (metadata via fake LLM; Gate 2 ×5; teaser cut;
   `TEASER_FINAL`; calendar; LAUNCH approve).
3. **Release:** compressed calendar; release admission + fake publish + verification per destination
   with a **seeded capability record** (T032's qualification itself is live-only — the offline suite
   seeds the records it flips); buffer/throughput counters tick (F-6).
4. **Cross-phase stress:** one amendment through A4 (an asset re-roll pre-publication) — fence bumps,
   stale results quarantined, dependent rebuilds; one reschedule (F §8.1) — date-bearing content
   rebuilt, published media untouched; a stale-hash decision refused at each gate.
5. **Record:** the evidence artifact (decision 9): parameters, fixture hashes, per-gate bindings,
   timings, verdict — committed.

**What it proves that per-phase tests don't:** (a) the **complete real handler registry** — no
`NOT_AVAILABLE` anywhere in the normal composition (A §2.7's refusal is per-unshipped-phase; after F
nothing may refuse); (b) **authority chains across phase boundaries** — STORY→CAST→Gate-2→TEASER→LAUNCH
bindings and hashes are mutually consistent in one lifecycle; (c) **the fence and revision discipline
propagate across every phase** in a single season (amendment visibility end to end); (d) **dispatch
requires both authorities** (F §7.1) at the composition level; (e) **the track model runs IDEA →
`PUBLISHED_VERIFIED` → `COMPLETE` without dead ends**; (f) one composition object graph serves every
phase — the wiring the pilot and production will run. It does **not** duplicate F-T8's 30-episode
release storm (V3-AT-29 stays F's; §6's release pass exercises the gates, not the failure catalogue).

**Bound:** target ≤ 15 min wall-clock under the CPU quota — a target that drives fixture tuning in G4,
not a promise; the gate itself is a **hard fail beyond 2× the target (30 min)**, with the measured time
recorded in the artifact (the T031-R5 §4 honesty convention).

---

## 7. The LIVE pilot (V3-AT-17; master §11, master §16.3; R-12.13)

### 7.0 Production vs publication reach, stated honestly (PG-1)

**P1/P2 produce four episodes.** LAUNCH — and therefore publication, release legs and verified-post
evidence — requires current approvals for the **first five consecutive episodes and the teaser**
(accepted F §6.2 item 5; master §9.2 item 3), and F's gate refuses LAUNCH while fewer than five
episodes hold current Gate 2 approvals. The four-episode pilot therefore **cannot reach LAUNCH through
the normal flow**, and this spec neither seeds an approval nor weakens F's gate to make it. What the
pilot *can* honestly produce at four episodes: **production throughput** (first Gate 2 approvals read
from F-6 — §7.4), quality acceptance (§7.3), cost/quota measurement and the report. **Publication
qualification remains blocked until five consecutive episodes and the teaser have current approvals.**
**Any additional pilot production — the fifth episode and teaser needed to reach LAUNCH inside the
pilot — requires a separately approved plan and envelope** (a new operator authorization with its own
quote and budget, the decision-4 discipline; the report's recommendation frames it — O-G9). The
per-destination claims are deferred with publication (§7.6 — OG-11) and the LIVE row (§12) records
master §16.3's throughput row UNMEASURED with a Mission Control card reading it from the first two
production weeks (OG-15): **G closes when AT-17 passes — pilots done, report signed, cost and quota
measured** — with no destination claimed and the throughput row open on the card, not blocking close.
This master-level mismatch is resolved here explicitly — it is the operator's extension decision,
never a spec shortcut.

### 7.1 The pilot profile and the runner

`deployment/pilot/` (compose project, port 8094 — the drill's fresh-project pattern; volumes
`pilot-pg`/`pilot-objects`; same image; O-G1). A pilot CLI (`python -m microdrama.ops.pilot`) with
`prepare / authorize-check / status / report` subcommands — offline-testable, no network in tests. The
runner **drives** the flow (it does not bypass it: every step goes through the real commands and gates);
its live legs are refusal-first without the recorded authorization — and the authorization guard is
**not runner-only** (decision 4/PG-4/OG-8: A2's `reserve()` refuses typed `PILOT_UNAUTHORIZED` without
a current recorded authorization for the season and step — every paid admission path reserves, so a
direct dispatch that bypasses the runner is still refused; LLM legs are gated by A0 §5.7 + the runtime
mode). The
runner is also the **sole writer of `PilotRunV3` phase/version rows** through those driven steps (§10's
commands bind authorization and threshold fields; nothing else appends phases).

### 7.2 P0 — planning, reduced cast, lock throughput (needs A0–C; master §11)

**Calibration is the reduced cast's initial batch (master §11 P0; OG-3, confirmed by OG-14 (a)).**
(1) Before STORY LOCK approval: the demand-list fit check (item 2) passes, and the operator records a
provisional rate-card quote. That quote is registered with C as a named exception, valid only for the
initial-batch `cast_v3.generate` jobs of the pilot season. The pilot season's `SEASON_SETUP` account
(A2 hard stop) bounds that spend.
(2) STORY LOCK approval fires C's entry helper as normal.
(3) The first O-C7 fairness batch's receipts replace the quote. The measured price/throughput
checkpoint is committed (§2.1b, cited by sha256). C's forecast recomputes before any re-roll or
generate-next is admitted, and the exception expires.
G adds no image-lane admission code.

2. **Full planning, steps 1–3** (B's planning steps: 1 Script Maker → LOCK, 2 bible, 3 episodes → STORY
   LOCK — B §3–§5; **step 4 is C's cast step**, started when C's handler registers, B:438): 24 episodes
   through the real `dramabox-llm` subscription (Opus bible/architect/season critic; Sonnet translation
   — B §7.2, master §10.1 roles). **Reduced-cast fit (PG-9):** the complete demand list B §4.3 derives
   from all 24 episodes (`SeasonDemandListV3`) must fit the reduced cast — the season's planning inputs
   are constrained to 2 characters and 2 locations up front, and the demand list is checked against
   that cast **before cast generation is enabled** (a demand item with no reduced-cast carrier is a
   P0 blocker, not a mid-generation surprise).
3. **Reduced step 4:** 2 characters, 2 locations, voices for both (Botnoi Studio manual upload — O-C1's
   decided intake), under the setup sub-budget (approved via A2 `approve_setup_budget` — the pilot
   envelope).
4. **N12 records:** planning wall-clock, quota-pause counts and window pacing from
   `llm_invocations`/`quota_observations` + scheduler firings.

**Critical path (honest):** the pilot is **ARISA-blocked end to end** — the initial cast batch (which
is the calibration) and every P1/P2 episode's image work all wait on C3 + ARISA-side adoption (§8).
Planning (item 2) and the voices (item 3) run ahead of that gate, with O-C7's configured
defaults as the interim forecast until the initial batch's receipts land.

### 7.3 P1 — one full episode, the screen (needs D accepted + T031 qualified; master §4.6 N36)

One episode end to end — directing (Sonnet via the gateway), render (the production native-render
adapter over the accepted T031 transport/recovery primitives), clip QA, edit, metadata, Gate 2 — plus
the **mixed-emotion exit check** (master §6 MA12: ≥80% of emotional/mixed-emotion shots reading
correctly, judged by the recorded Gate-2 human assessment; T031's S05/S06 — the grief and anger
emotion-coverage runs from neutral references — are the first evidence). Below threshold: the
**pre-agreed contingency** — **split coverage at speech-safe boundaries**: re-cut a mixed-emotion shot
into clips cut where no speech is mid-utterance (master §6's clip-length rule), so each clip carries one
expression — pre-agreed in the master itself (master §6 MA12, SPEC-v3.md:550-553). Switching to it
needs an operator decision with its projected clip/cost impact — the pilot run goes `SCREEN_REVIEW` →
operator decision, and **FAIL is that operator's terminal decision inside `SCREEN_REVIEW`** (decision
5), never an automatic switch. **The bot token is rotated before the pilot's first live bot send**
(decision 14 — the send itself occurs only inside a public-action-authorized leg, decision 3). P1 PASS
is durable (operator-signed thresholds via the §10 `confirm_live_thresholds(stage=P1_SCREEN)` command
— PG-12) and gates P2 (decision 5); billing/verification clear per the T031-R5 R5f pattern before P2
admission.

### 7.4 P2 — three more episodes, production throughput vs SLO (PG-1/PG-2)

Three further episodes, **produced and Gate-2 approved — not published** (§7.0: four episodes cannot
reach LAUNCH, so there are no release legs in the default pilot). What P2 measures is **production
throughput**, and F-6 measures that as **first Gate 2 approvals**, not publication dates (F §9:
`approved_episodes` = episodes whose *first* Gate 2 APPROVE fell inside the interval):

- **Approval pacing, not a release calendar:** the operator chooses **compressed target approval
  dates** for episodes 2–4 (the pacing input N12 records); there is no release calendar to compress
  without LAUNCH.
- **Read first-approval counts from complete F-6 intervals, preserving F's boundaries (PG-2):** the
  19:05 Asia/Bangkok trigger, the 24 h default interval, closed non-overlapping intervals, re-approvals
  never counted. A ~2–3-day pilot span yields at most two or three complete intervals — every span
  rate computed from them is reported as **preliminary**, its window named (§7.5).
- **Sustained and catch-up acceptance remain UNMEASURED until their required observation windows and
  approval counts exist (PG-2):** F's sustained rate is a rolling **7-day** aggregate over complete
  intervals — a span that short cannot fill it; F's catch-up is **≥2 approved episodes/day on 2
  consecutive days = four first approvals across two days**, and P2's three new episodes cannot supply
  four (P1's episode-1 approval is a *first* approval of its own interval, already counted wherever it
  fell — approvals accumulated earlier never become new approvals in later windows). Neither
  `confirm_live_thresholds` nor any other confirmation can convert missing evidence into PASS; the
  entries stay UNMEASURED (the operator may sign an *adaptation* recording how production will
  establish them — never a PASS). They become measurable only with the observation windows the
  extension (§7.0) or post-pilot production actually produces. **At pilot close they are recorded
  UNMEASURED and a Mission Control card reads them from the first two production weeks (OG-15) — the
  card completes master §16.3's throughput row, never a pilot confirmation.**
- **Buffer:** with no release instants there is no monitored `buffer_days` (F §6.3 is a RELEASING
  surface, enforced at LAUNCH); the report states the approved-ahead count against the operator's
  chosen dates as context, explicitly not the F §6.3 measure.
- **Cost:** at cost ≤ cap read from A2's accounts (master §9.4, master §16.3) — fully measurable at
  four episodes.
- **Non-LLM quota capture, honestly labelled (PG-14):** money is not a quota observation. For each
  provider the report states **quota units, source, window, concurrent usage and uncertainty — or an
  explicit `NOT_APPLICABLE`/`UNAVAILABLE`** where no quota surface exists; **charges are retained
  separately** (A2) and never presented as quota. Concretely: images — counts + throughput (source: C's
  qualification/lock records); GPU seconds — `pod_usage_intervals`; SFX and YuE2 — no quota surface
  (explicit `NOT_APPLICABLE`, charges only); Botnoi points — `OPERATOR_ATTESTED` (O-11), labelled as
  attestation, never as a measured observation.

### 7.5 `PILOT-REPORT.md` (master §11's contents, generated)

`pilot report` renders the DRAFT deterministically from the metering tables (decision 2's enumeration —
`llm_invocations`, `quota_observations`, `charges`, `cost_allocations`, `pod_usage_intervals`,
`release_throughput_observations`) — measured vs forecast clearly marked; cost per episode by provider
(cash / allocation / estimate — never summed blindly, master §11); **quota per provider per the §7.4
honesty rule** (units/source/window/concurrent usage/uncertainty, or explicit
`NOT_APPLICABLE`/`UNAVAILABLE`; charges separate; attestations labelled); planning wall-clock,
quota-pause counts, window pacing; **throughput with its window named and every short-span rate marked
preliminary (§7.4's production-approval span; F-6 complete intervals only), sustained and catch-up
rendered UNMEASURED where their windows do not exist — never PASS**; the master-§16.3 quality measures;
the **frozen-workload LLM comparison** (k frozen workloads per role run under both Opus and Sonnet,
usage from `llm_invocations`; O-G5); a claims section stating **"no destination claimed; publication
not in the default pilot (§7.0)"** (§7.6 — OG-11; the claim machinery itself is deferred);
**the disposition of the pilot's output** — published posts exist only if the
extension ran (they are evidence, never the launch product; keep or retire is the operator's sign-off
item), and the default pilot's disposition section says plainly that nothing was published and why
(§7.0); and a recommendation for the operator's master-§11 decision (LLM plan, pace, season start)
**that frames the §7.0 extension decision (O-G9) with its projected plan and envelope**. The operator
signs by a commit recording the report's sha256; threshold confirmations land in `PilotRunV3` (§10's
`confirm_live_thresholds`, staged per PG-12); the signed report plus the retained evidence closure
(§2.1b) are what §7.6's deferred `QUALIFIED` will require when the extension or first LAUNCH lands.

### 7.6 Per-destination LIVE claims — deferred past the default pilot (master §16.2; OG-11 (b))

`LiveClaimV3` and `record_live_claim` are **deferred to the O-G9 extension or the first production
LAUNCH** (operator, 18 Nov — §13 "Deferred after the pilot"): the default pilot records no destination
claim, and the report's claims section states **"no destination claimed; publication not in the
default pilot (§7.0)"**. When the extension or the first LAUNCH lands, the post-pilot package owns the
claims under master §16.2 with PG-11's discipline intact: **`QUALIFIED` is earned, never granted for
capability alone** — it requires the signed pilot report and the retained evidence closure (§2.1b),
completed applicable LIVE acceptance for the destination, current destination-specific T032
qualifications, and verified pilot posts bound to exact release identities (slot identities +
verification records) — which per §7.0 exist only on the extension path. **Missing any requirement
permits `HELD` only**; a `HELD` row names the missing requirement (the five-episode LAUNCH
qualification, the T032 capability, or the absent release legs), and a claim stores the report sha256,
the evidence-closure manifest sha256 and the qualification configuration identity, written to the
production store (§2.1b). Held destinations are excluded from every LIVE claim.

---

## 8. Cross-system lock, live half (V3-AT-28's live arm)

G owns **only the live test procedure**; C §5 owns the mechanism (flock + pinned inode + recovery
admission + fairness; C-T6 proved the offline half on isolated mounts). Prerequisites, all checked
before stage 1: C3 merged and the lock's `provider_qualifications` row current on the **real mount
topology** (the parent-directory bind — a file-only bind is ineligible, C's PC5-2); **ARISA-side
adoption** evidence (the shared recovery-admission protocol and the submit-through-final-poll hold in
ARISA's code — today absent, FM §5; coordinated with the ARISA owner, master §10.2); the operator's
authorization for any live submission (§7 discipline; a mini-envelope bounds it — O-G4).

- **Stage 1 — dry choreography (zero provider calls):** with the ARISA owner's coordination window,
  both real containers acquire/release the **real canonical inode**
  (`/root/AIVORA/arisa/studio/sfw/vertex-generation.lock`, read-only, seconds-scale holds): each side
  observes the other's hold as exclusion; the kill-after-admission-before-submit recovery choreography
  (C-T6's template) runs on an **isolated copy of the topology that mirrors the parent-directory bind**
  (a file-only copy would prove nothing about PC5-2's rule) — the canonical inode is never swapped or
  replaced while generators may run (C §5's PC-7 rule), so the swap→typed-BLOCKED case is proven only on
  the copy.
- **Stage 2 — one live pair (operator-authorized):** one real ARISA generation and one Drama live image
  job, interleaved; assert mutual exclusion and **configuration conformance with C's actual semantics
  (PG-14)**: the deployed configuration's **submission cutoff** is verified (O-C7's defaults —
  ≤8 images or ≤120 s *limiting new submissions*), and the pair never releases protection around
  unfinished work — the hold spans submit-through-final-poll (C §5/PC5-2), so "≤120 s per hold" as a
  total-hold reading would contradict C and is not asserted. One live pair checks that the deployed
  configuration matches C's bounds and that exclusion holds; behavior *under contention* is C-T6's
  simulated-competitor result, not this pair's. **The live restart choreography (PG-14):** a container
  restart mid-pair **leaves accepted remote work active** (never cancels or assumes it finished) and
  **proves the competing container cannot submit until reconciliation clears it** — shared recovery
  admission blocks the competitor while the accepted operation's outcome is unknown, exactly C §5's
  rule, here shown on the real topology. No overlap of provider processes across the restart. Evidence
  → `microdrama/evidence/at28-live-<date>.md` + the qualification row's evidence ref.

---

## 9. Live throughput reporting (master §16.3 / MA11)

No new surface: the report reads F-6 (closed intervals; complete-interval only; rolling aggregates
derived — F §9) and A2's accounts for cost-to-date; **the pilot's window is §7.4's
production-approval span, named in the report, its rates preliminary and its sustained/catch-up
entries UNMEASURED where the windows do not exist (PG-2)**. The SLO breach alert is F's bot wiring
(`slo.below`, `buffer.low`); G's live operation simply runs it (FM §6: the counters and alerts are F9's
offline deliverables — G's obligation is the *live measurement* and the report's throughput section).
Master §16.3's final row — "Throughput ≥ the master-§9.4 SLO at cost ≤ cap" — is signed with the
thresholds (§7.5 + the §10 `confirm_live_thresholds(stage=FINAL)` command), and **FINAL records PASS
only where the required windows and approval counts exist; missing evidence stays UNMEASURED and no
confirmation converts it (PG-2)**. **At pilot close the throughput row is recorded UNMEASURED and a
Mission Control card reads it from the first two production weeks (OG-15): G closes when AT-17 passes
— pilots done, report signed, cost and quota measured — with the throughput row open on the card.**

---

## 10. G commands (A1 note §6 format) and schedules

| Command | Actor | Scope / revision owner | Prerequisites | Effect | Events | Replay identity | Activation |
|---|---|---|---|---|---|---|---|
| `record_pilot_authorization(phase, doc_sha256s)` | Operator (human session + CSRF) | pilot run / the `PilotRunV3` phase | the signed authorization file exists; the phase is `PENDING` | binds the authorization to the phase (unlocks that leg's runner gate) | `pilot.authorized` | idempotency key | **G** |
| `confirm_live_thresholds(stage, measures, adjustments)` | Operator (human session + CSRF) | pilot run / `PilotRunV3` | **staged (PG-12): `stage=P1_SCREEN` — P1 quality evidence present (gates P2 after financial clearance); `stage=FINAL` — P1/P2 quality evidence and the available throughput windows** | `P1_SCREEN` records the P1 screen confirmations; `FINAL` records the master-§16.3 confirmations (any UNMEASURED entry recorded **as UNMEASURED with its signed adaptation, never as PASS** — §7.4); feeds the report's sign-off block; **a screen decision can never mark final throughput acceptance complete** | `pilot.thresholds_confirmed` | idempotency key | **G** |
| `authorize_domain_activation(composition ref, restore ref, rotation ref, authorization ref, dns ref)` | Operator (human session + CSRF) | production composition / `ProductionCompositionV3` | §3.5's checklist all present | writes/updates `ProductionCompositionV3` → `ACTIVATED` | `ops.domain_activated` | idempotency key | **G** |
| `record_restore_proof` (drill-internal) | System | backup set / the `RestoreProofV3` row | §5's procedure ran | writes the `RestoreProofV3` verdict (proof kind per §5.5) | `ops.restore_proven` | the backup-set identity | **G** |

**Invocation surface:** operator commands run from the operator admin console — A1 §6's human-session +
CSRF surface, the family convention. **`PilotRunV3` writers:** the runner (§7.1) appends phase/version
rows through the driven flow; the §10 commands above bind the listed fields; nothing else writes the
document.

**Schedules G adds:** `g.quota_pause` (GD1; 300 s). **Jobs G adds:** none (decision 1).

---

## 11. Build packages (in order; `make check` + V1 `make pilot` green at every gate)

Per-package prerequisites: **G1** — A1 (0028–0031) merged; **G2** — A0 + A6a/A6b; **G3** — A6 + F1
(publication rows); **G4/G5** — A–F accepted + D accepted; **G6** — A2 + C3; **G7** — C3 +
ARISA-side adoption evidence. **D acceptance gates the
render-live legs — G4's suite needs D's handlers in the composition, G5's render qualification and G6's
P1/P2 runbooks need D's contracts — not G1–G3** (store, pause/alert, restore are D-free and may build
ahead; G7 is C/ARISA-pinned, not D-pinned). T031 qualified with `feat/t031-fix3` merged for anything
render-live (N36); T032 records for any publication-live leg. Real migration numbers allocated in the
G1 note from the tail.

| Package | Builds | Gate | Design note | Create / modify |
|---|---|---|---|---|
| **G1** | `G-1` store + `OpsV3Store`; contracts bump (the three document types); the §2.2 crossing register delivered (GD1–GD5; the lock-order rows of §2 added to LOCK-ORDER §4 and the tracer registry — OG-7) | G-T1 | **Critiqued first** (migrations + crossings) | **Create** (migration, store module; the contracts bump modifies the generated contracts) |
| **G2** | Off-pace pause: the derived predicate, `g.quota_pause`, the **edge records** (`ops.llm_route_paused`/`ops.llm_route_resumed`, written on change only — PG-8/OG-6) with atomic edge/firing/alert commit, the scope-level alert, the Home banner reader; the no-fallback composition proof; **the GD4 gateway probe (+ the ai-route probe if needed)** — `GET /v1/quota`, the freshness policy (`Settings.llm_quota_fresh_s`), and the §4 dispatch-enforcement extension (A0 §5.7 territory, built in G2 — PG-3/PG5-1/OG-1) | G-T2 (V3-AT-14) | With the diff | **Modify** (schedule-registry registration and composition/gate wiring in A6b/A6c/A0 territory); Create: the banner reader, the edge-record writer, the gateway quota probe |
| **G3** | Composed restore: the drill extension (unclean seed **incl. the post-snapshot provider acceptance (PG-6)**, resume steps, objects extraction + **manifest closure verification**), `RestoreProofV3` writer, the scoped dedup statement + the **runbook-only** real-recovery fence/reconcile procedure (§5.4 — OG-9: the restored deployment boots with every provider switch off); **the shared backup entrypoint + timer files with the backup manifest** (§3.3); **the nightly control-proof runner — restore + verify only, starting no worker, scheduler or sender** (§5.5, OG-10) | G-T3 (V3-AT-32) | **Critiqued first** (ops-critical) | **Modify** `microdrama/deployment/staging/drill.sh` (steps 5–7 extended, step 6 routed through the shared entrypoint); Create: backup script + manifest writer + timer units |
| **G4** | The all-gate composition suite + fixtures + `make v3-allgates` + the evidence writer | G-T4 (V3-AT-34) | With the diff | **Modify** `microdrama/Makefile` (new target); Create: suite, fixtures, writer |
| **G5** | Composition completion: per-provider completion checks (the §3.1 startup/dispatch matrix), CPU-quota deployment units, the qualification procedure, `ProductionCompositionV3`, the activation checklist + command | G-T5 | With the diff | **Modify** composition startup/dispatch checks (A6c territory); Create: units, procedure |
| **G6** | Pilot scaffolding: the pilot profile, the runner CLI, authorization/envelope gates **at one chokepoint (decision 4/PG-4/OG-8: A2's `reserve()` refuses typed `PILOT_UNAUTHORIZED` in the pilot profile unless `PilotRunV3` holds a current recorded authorization — plan hash, quote hash, deadline — covering every paid admission path by construction; LLM legs by A0 §5.7 + the runtime mode)**, the frozen-workload harness, the `PILOT-REPORT.md` generator **+ the committed seeded dataset `X/fixtures/pilot_report/` and its golden (OG-16)**, the hash-manifested evidence closure + terminal-closure flow (§2.1b, PG-10) | G-T6 | **Critiqued first** (money paths) | **Create**; the `reserve()` chokepoint modifies A2 territory |
| **G7** | Live procedures pack: the AT-28 live procedure (§8), the P0–P2 runbooks (dry-run modes) at `deployment/pilot/runbooks/` **including the effect-mode leg-boundary choreography (decision 3, PG-13) and the §7.0 extension-decision procedure**, the staged threshold flow (§10, PG-12; the live-claim flow is deferred with the claims — §7.6/OG-11) | G-T7 | **Critiqued first** (money/locks) | **Create** |

**Routing:** GLM builds each package (`ai-route build -w`); Codex critiques the G1/G3/G6/G7 notes and
reviews every diff; one package at a time. **All offline gates run under the workspace CPU quota.**

---

## 12. Acceptance (offline unless marked LIVE; real PostgreSQL for transaction tests; pytest
`--basetemp` under the session scratchpad)

**Bolding key:** a bold row carries a master V3-AT id (G-T2/T3/T4 and the LIVE execution row); in §11,
bold marks the critiqued-first packages. G-T2, G-T4 and G-T5 hold their assertions in the enumerated
lists below the table — one observable per bullet, so each can be ticked independently.

| Test | Package | Proves |
|---|---|---|
| G-T1 | G1 | `G-1` applies on a populated V1+V2+V3 database; guards present (no delete, no truncate, integer-only numbers) and the store's document-type catalog lists exactly the three G types; documents roundtrip hash-verified; applied migrations unchanged; generated contracts zero drift |
| **G-T2 (V3-AT-14)** | G2 | Off-pace pause, alert and Home surface through the production composition — assertions (a)–(i) below |
| **G-T3 (V3-AT-32)** | G3 | The §5.1 procedure on the unclean world: restore + resume with **zero duplicate submits** (fake provider counts) — **including the provider acceptance that landed after the DB snapshot, whose external state is preserved across restore (PG-6: discovered by reconcile and adopted, never resubmitted)**; at most the latest missed period fired; the ambiguous notification **retried at most once, flagged `possible_duplicate`, then delivered or dead-lettered**; no duplicated publication; **the manifest's referenced closure verified after extraction, and injected failure cases — a missing object, a corrupted byte, a mismatched backup set — each fail the proof (PG-7)**; `RestoreProofV3` verdict PASS and its §5.4 statement (deduplication *for recovered identities*) matches the observed behaviour; a drained-world control run also passes; **the restored composition starts with every per-provider switch off and submits nothing (OG-9)**; the timer unit files are present and invoke the one shared backup entrypoint the drill uses, and **the nightly control proof restores + verifies only — manifest closure, migration head, app health/login — and starts no worker, scheduler or sender (OG-10)** |
| **G-T4 (V3-AT-34)** | G4 | The §6 suite over one season, all real handlers, fake providers — assertions (a)–(j) below |
| G-T5 | G5 | Fail-closed completion and activation per the §3.1 startup-vs-dispatch matrix — assertions (a)–(f) below |
| G-T6 | G6 | The runner refuses every live leg without the recorded authorization (hash-bound; a wrong sha refused); **the authorization guard (decision 4/PG-4/OG-8) refuses: a direct dispatch that bypasses the runner (worker/scheduler path), a stale or drifted plan hash, an expired authorization, and a retry of an already-admitted effect outside the remaining envelope — tested at `reserve()`, plus a structural test that every paid `provider_ops.begin` in the pilot profile carries a `reservation_id`**; **the §7.2 provisional-quote scope (OG-3/OG-14), dry: the provisional quote admits only initial-batch `cast_v3.generate` jobs of the pilot season; a re-roll or generate-next before the measured checkpoint is refused typed (C's O-C4 BLOCKED)**; the envelope is the account hard-stop (a leg over the setup budget is refused); the generator's output over the committed seeded dataset `X/fixtures/pilot_report/` matches the committed golden `PILOT-REPORT.golden.md` byte for byte, and the golden contains the eight master-§11 headings in order, and **per-provider quota lines per the §7.4 rule (units/source/window/concurrency/uncertainty or explicit `NOT_APPLICABLE`/`UNAVAILABLE`; charges separate; attestations labelled — PG-14)**; the frozen-workload harness records **each role's usage under both models** (4 roles × 2 — O-G5); **the staged threshold flow (§10, PG-12): `confirm_live_thresholds(stage=P1_SCREEN)` accepts P1 quality evidence and gates P2 after financial clearance, `stage=FINAL` evaluates P1/P2 quality and the available throughput windows, and a screen decision cannot mark final throughput acceptance complete — a FINAL attempt to record PASS where the window does not exist is refused (PG-2)**; **the hash-manifested evidence closure (§2.1b, PG-10) verifies without the source DB/volumes, and terminal closure exists for PASS, FAIL and ABORTED**; no test touches the network |
| G-T7 | G7 | The AT-28 dry choreography on an isolated copy mirroring the parent-directory bind topology, with **C-T6's simulated-competitor harness playing the ARISA side**: exclusion, kill-after-admission recovery, swap→typed BLOCKED (real-inode holds coordinated in the runbook); the P0–P2 runbooks' dry-run modes execute end to end against fakes, **including the effect-mode leg-boundary choreography (decision 3, PG-13: stop admission → reconcile active effects → stop processes → switch mode → restart matching, with both modes' allowed-effect bounds never widened)** |
| G-T8 | all | `make check` + V1 `make pilot` green at every package gate; `make v3-allgates` green at G4 and before any live qualification |
| **LIVE** | execution (operator) | V3-AT-17 and master §16.3 complete only through the operator-gated P0–P2 execution with evidence: pilots complete; `PILOT-REPORT.md` signed with measured per-episode cost and quota per provider (§7.4's honesty rule); master §16.3 thresholds confirmed via `confirm_live_thresholds(stage=FINAL)` **with missing evidence recorded UNMEASURED, never converted by confirmation (PG-1/PG-2)**; **master §16.3's throughput row is recorded UNMEASURED at pilot close and becomes a Mission Control card read from the first two production weeks (OG-15)**; AT-28's live stage recorded; **no destination claim is recorded in the default pilot (§7.6 — OG-11)**. **G closes when AT-17 passes — pilots done, report signed, cost and quota measured (OG-15); the throughput row completes on the card, post-pilot. G's packages never spend — this row passes outside the build, by the operator's hand** |

**G-T2 assertions (one observable each):**

- **(a) Test seam:** the production composition is built by the one composition factory with the
  production role's configuration, against real PostgreSQL; the only substitution is the LLM gateway —
  A0's fake (A0 §5.8's interface + fakes) bound at the gateway interface, with qualification rows seeded
  for the fake's identity. No second composition is created; the production composition's own
  `OFFLINE_MOCK` refusal is G-T5(e)'s assertion, not loosened here.
- (b) `PACE_WEEK` refusal → LLM-dependent jobs defer `WAITING_QUOTA` with job `retry_at` = now +
  clamp(week_reset − now, 60 s, 6 h) (A0 §5.1). The unclamped week reset is preserved in
  `llm_invocation_attempts.retry_at_ms` and carried as the alert's `retry_at`.
- (c) `QUOTA_UNREADABLE` → the route pause holds new dispatch and every LLM job defers.
- (d) a `PACE_WEEK` deferral whose `retry_at` A0 §5.1 clamped (60 s–6 h) keeps the episode open — no
  spurious falling/rising pair mid-pause.
- (e) the scope-level alert fires exactly once per pause episode (rising edge; no spam across ticks or
  restarts — the durable edge records of §4/PG-8: the edge append, the firing identity and any
  rising-edge alert commit atomically, so **a rolled-back evaluation leaves no partial record and
  cannot half-alert, and restart around either edge — pause or recovery — neither re-opens a closed
  episode nor re-fires its alert**).
- (f) per-job `QUOTA_5H`/`CONCURRENCY` stays per-job (no scope alert).
- (g) exactly one live LLM route exists and enabling an API adapter is refused (A0 §5.8).
- (h) recovery resumes work; non-LLM tracks continue throughout — **recovery is driven by the GD4
  probe's launch-free read (PG-3/OG-1): fresh readable, on-pace evidence supersedes prior
  refusals automatically, with no model dispatch required to un-pause, and an isolation failure
  (policy-identity mismatch) keeps the pause and requires requalification.** PG5-1's setup holds:
  the recovery is asserted **with an old non-terminal `PACE_WEEK` deferral row still present** — the
  pause clears, dispatch resumes, and the old row keeps only its own retry clamp; it holds nothing.
- (i) the route pause renders on Home as a scope-level banner derived from the episode record (never
  from per-job `track_waits` rows), has no dismissal control, and clears on recovery; a second pause
  episode after recovery renders again.

**G-T4 assertions (one observable each):**

- (a) every gate approves through the real decision transaction;
- (b) a stale hash is refused at each gate;
- (c) the STORY→CAST→Gate-2→TEASER→LAUNCH authority chain is consistent in one lifecycle;
- (d) dispatch requires both authorities (F §7.1) at the composition level;
- (e) the amendment fences cross-phase work, with stale results quarantined;
- (f) the reschedule rebuilds date-bearing content only; published media stay immutable;
- (g) the five produced episodes reach `PUBLISHED_VERIFIED` per destination;
- (h) the season reaches `COMPLETE` with the unproduced remainder closed out through F's
  `close_out_episode` (its first composed exercise);
- (i) the evidence artifact is written with parameters, fixture hashes, per-gate bindings and timings;
- (j) the runtime bound holds as a hard gate: fail beyond 30 min (2× the §6 target), measured time
  recorded.

**G-T5 assertions — the startup-vs-dispatch matrix (§3.1):**

- (a) a provider **enabled in configuration** (switch on) missing its qualification row, rights record
  or (paid kinds) price → **startup refuses**, naming the provider and the missing piece (never
  zero-priced);
- (b) a provider whose switch is off is merely disabled — the composition starts and its jobs defer
  with the typed reason (the normal pre-qualification state);
- (c) a qualification row expiring after startup → **dispatch refuses typed** (defense in depth);
- (d) the activation checklist refuses without each of: restore proof, scheduler health, bot-token
  rotation record, operator authorization, DNS ref (§3.5);
- (e) staging unchanged: `OFFLINE_MOCK` guards intact, including the production composition's refusal
  to start in it;
- (f) `systemd-analyze verify` passes on each unit file, and each declares `CPUQuota=45%`.

---

## 13. Requirement trace

| R-ID / AT | Where |
|---|---|
| R-11.1 (domain, owner login, TLS) | §3.5, §10; G-T5 |
| R-12.10 (scheduler, backups, per-provider live switch) | §3.1, §3.3, §3.5; G-T3, G-T5 |
| R-12.11 (live providers wired and qualified) | §3.1–§3.2 (G qualifies; C/D/F/T032 wire); G-T5 |
| R-12.13 (cost/quota meter + pilot before pace) | §7 (superseded-for-pilot per V3C-1, decision 13); G-T6 **+ LIVE** |
| V3-AT-14 | §4; G-T2 |
| V3-AT-17 (LIVE) | §7; G-T6 + LIVE |
| V3-AT-32 | §5; G-T3 |
| V3-AT-34 | §6; G-T4 |
| V3-AT-28 (live half) | §8; G-T7 + LIVE |
| MA11 (master §16.3 LIVE thresholds) | §7.4, §9; the LIVE row |

### Deferred after the pilot (operator rulings, 18 Nov 2026)

Removed from G's packages, tests and acceptance mapping; each returns post-pilot:

| Deferred item | Owning package |
|---|---|
| Per-destination LIVE claims — the `LiveClaimV3` type, the `record_live_claim` command, the `pilot.claim_recorded` event and G-T7's held-destination assertion (OG-11 (b)) | the **O-G9 extension or the first production LAUNCH** (a post-pilot G package, unnumbered — the extension's approved plan assigns it). Until then the report's claims section states "no destination claimed; publication not in the default pilot (§7.0)", and the claim requirements ride with master §16.2/PG-11's discipline as written in §7.6 |
| Master §16.3's throughput row (OG-15 (a)) | recorded **UNMEASURED** at pilot close; a **Mission Control card** reads it from the first two production weeks. G closes when AT-17 passes (pilots done, report signed, cost and quota measured). Recorded in SPEC-v3 §16.3 |

---

## 14. Open questions (each with a recommendation)

| # | Question | Recommendation |
|---|---|---|
| O-G1 | Pilot profile topology: separate compose project + volumes vs a schema in the shared DB | **Separate compose project** (port 8094, own volumes, same image — the drill pattern); a shared-DB schema risks the operator's real data and weakens mode isolation |
| O-G2 | Nightly backup execution (the runbook's restic step is unexecuted — FM §1) | Ship the **timer-ready backup script + systemd unit** (operator-installed), with the nightly **control proof** of §5.5 on each timer window's set (restore + verify only — nothing starts, OG-10); the unclean-world proof runs per §5.1 at G3's gate and pre-live; restic inclusion stays the operator's separate decision |
| O-G3 | Image price bootstrap: C's forecast is BLOCKED on an unknown price (O-C4), but measuring requires spending | The operator records a **provisional rate-card quote** admitting the reduced cast's initial batch inside the envelope — **registered with C as an explicit provisional-price exception (GD5, OG-3/OG-14): named, visible on C's forecast panel, valid only for the pilot season's initial-batch `cast_v3.generate` jobs — never for a re-roll, generate-next or later episodes**; measured receipts replace it and the forecast recomputes — the cap bounds exposure either way |
| O-G4 | AT-28 live-test scheduling risk (ARISA-side adoption is the long pole — FM §5) | Two stages (dry choreography, then **one** live pair), both operator-authorized; a mini-envelope bounds the live spend; the procedure declares adoption a hard prerequisite and escalates to the operator if lagging |
| O-G5 | Frozen-workload comparison size (subscription quota is the scarce resource) | **k=2 per role** over the four per-episode LLM roles (bible, architect, **directing**, metadata — the master-§10.1 role split's recurring per-episode steps across B/D/F, the ones the O-5 decision prices), bounded `max_budget_microusd` per call (A0 §3.1) — enough for the master-§10.1 comparison without eating the pilot's window |
| O-G6 | Is the all-gate suite in `make check`? | **No** — a dedicated `make v3-allgates` target, run at G4 and before any live qualification (G-T8's cadence); a one-season smoke variant may join `make check` later if it stays <60 s |
| O-G7 | `PILOT-REPORT.md` location | `docs/microdrama-system/v3-workflow/PILOT-REPORT.md` (the master names it bare; beside the specs is where the master-§11 decision is read) |
| O-G8 | Does the pilot profile need the sender/bot live? | The bot sends to the operator's real chat with a **token rotated before the first live send** (decision 14 — the chat-exposed token is never live). **PG-13 discipline: live sends occur only inside a public-action-authorized (`CONTROLLED_ACCOUNT_TEST`) leg — never alongside paid generation, whose `PAID_BENCHMARK` legs deny public actions and never widen their bounds.** What the paid legs measure without sends is still real evidence: pause-episode detection, the GD2 event, the evaluation records and the Home banner (§4); the *live delivery* of an alert is observed in a dedicated send leg the operator schedules — one such leg during P1/P2 is recommended so at least one pause alert is seen end to end — with §3.5's checklist re-checking the rotation record at activation |
| O-G9 | Does the pilot extend past four episodes to reach LAUNCH (PG-1)? | **Only by a separately approved plan and envelope** (decision 4's discipline): the default pilot reports production-only and its recommendation frames the extension (fifth episode + teaser → LAUNCH → release legs → §7.6 `QUALIFIED` becomes reachable) with projected plan, quote and budget; without it, no destination is claimed in the default pilot (§7.6 — OG-11) and the sustained/catch-up entries stay UNMEASURED (a Mission Control card reads them from the first two production weeks — OG-15). Recommended: decide at the report sign-off, on the measured numbers |

---

## 15. Risks and limits

| Risk | Limit / mitigation | Owner |
|---|---|---|
| Subscription quota exhausts mid-pilot (a full season's planning calls — 24 episodes through every planning role — through a max-concurrency-1 gateway) | the pause/alert path is *part of the pilot's evidence* (N12); window pacing reported; the operator paces or pauses between phases | Operator |
| Live image spend exceeds the envelope | the setup sub-budget is a hard stop (A2); the initial cast batch (which is the calibration — OG-3) is bounded by it directly; measured prices replace provisional ones | Operator (O-G3) |
| T032 delays block publication qualification | claims are deferred with publication (§7.6 — OG-11): the default pilot records no claim; master §16.2's per-destination discipline (held destinations excluded, never faked) applies when the extension/first LAUNCH lands | T032 |
| ARISA-side lock adoption lags — and it blocks the pilot's critical path end to end (the initial cast batch, every P1/P2 episode; §7.2) | AT-28's live stage is a hard-prerequisite procedure; the pilot's image legs stay disabled until adoption + qualification (master §10.2); planning steps 1–3 and voices run ahead with O-C7 defaults | ARISA owner |
| The unclean-restore drill grows brittle with schema drift | G-T3 runs at G3's gate and pre-live (the heaviest test deliberately not on every package gate); the drill is versioned with the composition | G3 builder |
| Host CPU contention (all-gates suite, pilot edit/render) | CPUQuota on every heavy run, unconditionally (decision 12); the suite's runtime bound is a gate (G-T4 j) | G builders |
| Pilot-profile drift from the production composition | both build from the one composition factory; the qualification record pins the config hash | G5 builder |
| The alert episode's durable state is mis-reconstructed after a restart | the episode runs from a durably recorded `ops.llm_route_paused` edge to the next `ops.llm_route_resumed`; after a restart the latest edge is the state — the edge records of §4 (PG-8/OG-6), committed atomically with the firing identity and any alert; G-T2(d)/(e) assert exactly this across ticks, rollbacks and restarts — a wrong reconstruction fails loudly at G2's gate | G2 builder |
| Pilot/restore evidence lost at profile teardown (the drill pattern ends `down -v`) | the durable-home rule (§2.1b): sha256-bound file exports at every phase close; teardown only after the report sign-off; G-T6 asserts the export | G6 builder |
| P2's window cannot express the production SLO's rolling 7-day rate, and 3 new episodes cannot supply catch-up's 4 first approvals over 2 days | §7.4 (PG-2): first-approval counts read from complete F-6 intervals preserving F's boundaries; span rates reported preliminary with the window named; **sustained and catch-up stay UNMEASURED until their windows/counts exist — confirmation cannot convert them**; they complete only via the O-G9 extension or post-pilot production — at close they are recorded UNMEASURED and a Mission Control card reads them from the first two production weeks (OG-15) | Operator |
| Four episodes cannot reach LAUNCH: publication qualification and verified-post evidence are unreachable in the default pilot | §7.0 (PG-1) states it explicitly: production throughput is the pilot's measurable; publication stays blocked until five consecutive episodes + teaser hold current approvals; the extension needs a separately approved plan and envelope (O-G9); no approval is ever seeded and F's gate is never weakened; the per-destination claims are themselves deferred past the default pilot (§7.6 — OG-11) | Operator |
| A mode-leg handoff leaves an effect in flight across the boundary (paid work running when a public-action leg starts, or vice versa) | the decision-3 choreography (PG-13) is fixed-order — stop new admission, reconcile active effects, stop processes, switch, restart — and each leg's mode bounds are never widened; the runbook's dry-run rehearses it (G-T7) | Operator + G7 builder |
| The provisional rate-card quote is used beyond the initial batch | the exception is registered with C (GD5) and valid only for the pilot season's initial-batch `cast_v3.generate` jobs; C's O-C4 refuses a re-roll or generate-next typed before the measured checkpoint; measured receipts replace the quote and the forecast recomputes | C3 builder |
| Upstream volatility: no D spec yet, T031-fix3 unmerged until N36, A-line worktrees unmerged | every D-dependent obligation is a pinned prerequisite (header); D-pinned packages (G4–G6) wait; prerequisites re-checked at each package gate | Orchestrator |

Master-level risks and their owners: master §18 (quota terms, throughput SLO, cap changes).

---

## 16. Alternatives rejected (one per major choice)

| Choice | Rejected alternative | Why rejected |
|---|---|---|
| One ops document store (`G-1`) | Per-record tables | mirrors B/C/E/F: one guard/hash/allowlist story; per-record tables duplicate the sealing machinery per type. The merged tree already runs one physical sealed store with many types (M/0019) — G's three types are a fifth type family in it; the family-level consolidation question this deepens is recorded for the master's next revision, and the G1 note reuses the existing sealing implementation rather than reimplementing it |
| Existing tables + documents for quota | A second quota-observations table (non-LLM) | LLM quota is A0's `quota_observations` (master §10.0's intent); image constraint is throughput; the rest is money (charges) or attestation — a second table would model nothing that exists |
| Generated `PILOT-REPORT.md` DRAFT + operator sign-off | A hand-written report | master §11 demands measured numbers from the metering tables (decision 2's enumeration); hand-copying invites exactly the blind-summing master §11 forbids |
| The pilot is the flow | A fixture-driven pilot | the pilot's product *is* evidence about the real flow (quota pauses, window pacing, lock throughput); fixtures cannot measure those |
| AT-34 with all real handlers + fake providers | Test gate handlers (the A-T17 idiom) | the composition's completeness is the thing AT-34 proves; test handlers would prove the shell only (A §2.7) |
| Jobless `track.wait_started` variant (GD2) | A new `production.paused` event name | master §3.3's event list is binding vocabulary; a scope-level "quota wait" is within it — extend the payload, not the name |
| Polled pause edge at the catalog's fastest cadence, 300 s (§4) | Event-driven emission at the A0 §5.7 dispatch gate | the falling edge has no event source (A §8.4 has no wait-ended event; GD2 extends payloads, never names), and once every LLM job has deferred, dispatch traffic stops — gate-side emission goes silent exactly during the longest pauses; the poller is traffic-independent and its evaluation records are the episode memory, all for alert latency already bounded by the GD4 freshness policy's recovery horizon. 300 s keeps the cadence inside the existing catalog class (`registry.py:129/:135`) |
| A0 extension: a bounded, launch-free quota refresh with one freshness policy (GD4, §4) | The dispatch gate as the un-pause reader (v0.2's wording) | A0's stored observations are keyed `(invocation_id, attempt)` (A0 §5.6) — results of invocations, not a stream any reader can refresh; blocking dispatch on the last unreadable result can prevent the very invocation that would produce a newer one, so a dispatch-dependent un-pause can deadlock behind the pause it should clear. The extension refreshes independently of model dispatch, and enforcement + alert sharing its one freshness policy is what keeps them from silently disagreeing |
| The §4 pause predicate reads GD4's latest evidence under the freshness policy (PG5-1) | v0.3's clause: any non-terminal `PACE_WEEK` deferral holds the pause regardless of its `retry_at` | a latch no fresh observation can clear: GD4's on-pace refresh would leave the route paused for the week's remainder, contradicting the recovery clause the same section promises. The deferral rows are the pause's *effects*; deriving the predicate from its cause keeps recovery automatic while the week reset and the per-job clamps keep their own, separate meanings |
| Calibration is the reduced cast's initial batch, admitted through C's O-C4 provisional-price exception (§7.2, OG-3/OG-14) | A separate, admission-distinguished calibration workload behind image-lane guards (v0.4's PG5-3 fix) | a distinct workload has no job kind, command or account — C's only image job is `cast_v3.generate`, fired by the entry helper after setup approval + STORY LOCK (C:78-85, :695), so building it means inventing a job kind (decision 1 forbids). The initial batch *is* the measurement (master §11 P0), the setup sub-budget (A2 hard stop) bounds it, and the first O-C7 fairness batch's receipts replace the quote |
| Edge records (`ops.llm_route_paused`/`ops.llm_route_resumed`) appended to the transactional event log on change only (§4, PG-8/OG-6) | Evaluation payload columns on A6b's `scheduler_firings` | A6b's shape carries period identity and timing only (`A6b-1`), and firing deduplication does not remember a falling edge anyway; adding payload columns would reopen an accepted A-line migration for a G need, while the append-only transactional event log already exists (GD3's sink) and lets an edge + firing identity + rising-edge alert commit as one transaction — rollback-safe and restart-reconstructable; only edges are written, so a held state writes nothing across ticks |
| Production store authoritative + sha256-bound file exports for ephemeral-profile records (§2.1b) | Pilot-DB-only records | a LIVE claim whose evidence dangles after `down -v` is a qualification artifact without durable evidence (decision 9 generalized); the export step makes every phase's landing refs verifiable from the committed tree |
| One shared backup entrypoint for drill and timer (§3.3/§5.5) | A standalone timer script beside the drill's inline shell | two implementations fork exactly the code path AT-32's proof rests on — the nightly proof would validate whatever the timer runs while the drill exercises something else |
| Evidence file for the all-gates run record | A DB row | tests run against ephemeral databases; the durable record must survive them (the T031 evidence convention) |
| G qualifies C/D/F adapters | G builds/rebuilds the live adapters | R-12.11's wiring is phase-owned (C §5, D, F); a second adapter lineage would fork the fail-closed switches G exists to prove |

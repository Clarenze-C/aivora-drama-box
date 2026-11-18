# Codex review: the A3 build (one round): revision fence, cancellation, stale quarantine, per-queue workers

Orchestrator: Opus, 18 Nov 2026. This is a money and safety path, so review it for correctness, not
style. GLM wrote the code; Codex wrote none of it. Under the round budget this is the build's only
full review. After it come one GLM fix round, for BLOCKING findings in production code only, and one
check scoped to those fixes. Tag a finding BLOCKING only if it would ship a real defect: money lost or
double-counted, a stale or cancelled write applied, a paid submit duplicated, or a lock-order
violation that can deadlock. Everything else is SHOULD-FIX or NIT, and becomes a card.

## Scope

- Repo: `/root/AIVORA/drama-box/.scratch/a0d-gateway` (branch `feat/a0d-gateway`). Read-only.
- Diff: `7d580fc..86f6e2e` (7 commits, P0–P6; 38 files, about +8.6k lines).
- Ignore the untracked `microdrama/tests/integration/v3/test_zz_probe.py`; it is a neutralized
  stub.
- The orchestrator is running the full gate (`make check` + `make pilot`, tracer in enforce mode)
  in a separate pinned checkout. **Do not run the integration suite or any race test.** Use static
  reading, in-memory probes and targeted unit tests only.

## Binding inputs

All in the main checkout, `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:

1. **`LOCK-ORDER.md` v1.3**: ranks 0–7b, LO-1..8, guards, leaves, waivers W1–W3, tracer §7,
   rulings §6 (A3 errata: 451047/451048/451049 are blocking `pg_advisory_xact_lock`, not
   try-locks) and §10. It wins over the A3 note's §7 wherever they differ.
2. **`A3-design-note.md` v1.3**: approved at Codex R5 (`codex-a3-r5.md`). Every section is
   normative, especially §3.2, §4.1, §5.1, §6.1, §7 and §9.
3. **`a3-build-REPORT.md`**: the package record, red/green node ids, transaction inventory, V1
   lock-sequence changes, and Deviations.

## What to check, in priority order

1. **§3.2, the admission versus observation/settlement split, at every call site.** Admission
   refuses on a stale fence. Observation and settlement of already-begun money never drop or
   double-count: a stale result is quarantined (`stale_artifacts`) while the money settles
   normally (N3-6). List every call site and its classification, and flag any site that is
   misclassified or missing.
2. **The fence itself.**
   - `fence` / `fence_classify` and the single scope-resolution helper.
   - The season, episode and extension scopes. P1 reads an extension's `closed_at` as its cancel
     signal.
   - The future-fence → `Conflict` mapping (deviation P1).
   - Migration 0035's CHECKs (`jobs` fence input; `stale_artifacts`, N3-4).
   - The bytes of 0001–0034 are untouched.
3. **Cancellation and recovery (§4, §4.1, §6, §6.1).**
   - `cancel_in` and the sweep; `ScopeCancelled`.
   - `adopt_confirmed_cancels` (including AD-11) and `settle_cancelled_operations`. Cancelled
     operations recover only through the authorised V3 path.
   - `cancel_season` / `cancel_episode` / `rewind_for_amendment`: coordinator-only (OQ-4), scope
     separation, replay identity, and the sweep-status enumeration.
   - Deviation P3, which bumps and sweeps only the marked scopes: confirm it against §6/§6.1.
4. **Lock order in code.** For each row of the report's transaction inventory, confirm the code
   takes its locks in the stated rank sequence (LOCK-ORDER v1.3). Pay particular attention to:
   - the V3 paid begin/rearm order (N3R3-2);
   - the cancellation sweep against begin/settle;
   - `rewind_for_amendment`'s mark-order loop (#2a → {#2b, #3} → #5 under LO-3).

   Also check the report's claim that V1 lock sequences are unchanged.
5. **Per-queue workers (§5, §5.1).**
   - `--queues` / `--name`.
   - The N3-9 session name lock on a dedicated connection.
   - The N3R3-3 incarnation fence: `name#token` lease identity, and an ownership check before
     every claim and every guarded write.

   A worker that lost its incarnation must never write.
6. **The tests, which you check explicitly:**
   - **A-T8**: the whole row, with real subprocesses.
   - **A-T12a**.
   - **A-T16**, A3 part.
   - **A-T18**: exactly one submit through real process deaths, a durable provider journal, and
     no lease revival at every boundary.
   - the seven §7 competing-transaction tests, in both synchronized orders.

   For each one, ask: does it assert the requirement, and would it fail without the code it claims
   to cover? Races must use real connections, a bounded `lock_timeout`, and barriers where §9
   puts them. Assess the two P4 test-construction findings (the FK KEY-SHARE park point; the
   settle-then-rearm race that cannot be constructed): agree or object.
7. **The tracer is still a real net.**
   - It is in enforce mode for the whole suite by default.
   - No new blanket registry entries.
   - K1/K1b/K2/K3 entries stay gone.

   List every registry entry A3 added or changed.
8. **The design-level deviation `WorkerDeployment.v3_job_types` (P6).**
   - Does it keep A1 §7's guarantee that an undeclared V3 job refuses with `WORKFLOW_MISMATCH` and
     never falls through to a V1 handler?
   - Is production composition still default-off?
   - Can anything outside tests declare types today?

   Agree or object.
9. **D-7's `forecast_gate_blockers` dispatch gate.** It is evaluated live per admission and never
   cached, and production registers none.

## Output

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a3.md`:
- verdict **ACCEPT** or **FIX-REQUIRED** (FIX-REQUIRED only when at least one finding is BLOCKING);
- findings ranked most severe first: `A3R-n — BLOCKING | SHOULD-FIX | NIT`, then `file:line`, a
  reproduction or evidence, and the exact fix;
- at most 15 findings; anything beyond that in one line each under "Minor";
- the §3.2 call-site table;
- one line per report deviation: agree or object;
- the registry entries A3 added or changed;
- validation performed.

Never print environment variables, keys or tokens.

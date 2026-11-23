# Codex review: the A2 build (one round) — budget hierarchy, steps, cap amendments, lookup, STORY LOCK attach, Costs API

Orchestrator: Opus, 17 Nov 2026. This is a money path; review for correctness, not style. GLM wrote the
code; Codex wrote none of it.

## Scope

- Repo: `/root/AIVORA/drama-box/.scratch/a0d-gateway` (branch `feat/a0d-gateway`).
- Diff: `307a81e..825bf0f` (8 commits, P0–P6). Read-only.
- The orchestrator is running the full gate (`make check` + `make pilot`, tracer in enforce mode) in a
  pinned checkout. **Do not run the integration suite.** Use static reading, in-memory probes and
  targeted unit tests only.

## Binding inputs (main checkout, `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`)

1. `LOCK-ORDER.md` **v1.2**: ranks, rules LO-1..8, guards, leaves, waivers W1–W3, known defects
   K1/K1b/K2/K3, tracer spec §7, and the orchestrator's bootstrap rulings in §10.
2. `A2-design-note.md` v1.5: every § is normative, especially §8.2's rank sequences, §8.3 and §10.
3. `a2-build-REPORT.md`: package record, bootstrap and W2 tables, transaction inventory, deviations
   D-1..D-8.

## What to check, in priority order

1. **Lock order in code.** For each row of the report's transaction inventory, confirm that the code
   takes the locks in the stated rank sequence. Pay particular attention to:
   - ingestion and verification plan-first, including 451047 (N2R4-2);
   - `settle_billed_lease`, `resolve_billing_recovery` and `expire_stale`;
   - `_verify_invoice` (LO-C3);
   - LO-C2's ancestry-constrained child locks in `lock_scope_track`, `_lock_extension` and
     `open_gate`.

   Also check the claim that V1 lock sequences are byte-identical.
2. **The tracer is a real net.**
   - It runs in enforce mode for the whole suite by default.
   - Registry entries are scoped to call sites, not blanket.
   - **C1, C2 and C3 must no longer be classified (non-raising) in the registry**, because A2 fixed
     them. A leftover entry would hide a regression. Say exactly which entries remain and whether each
     one should.
   - W1, W2, W3, K1, K1b, K2 and K3 stay classified until V1-LOCKFIX.
3. **Migrations 0032–0034.**
   - Correctness of the schema and triggers.
   - D-1: every 0034 body is schema-qualified, works under a hostile `search_path` including the
     deferred guard at COMMIT, and the `ALTER FUNCTION` on 0009's function is sound.
   - The cap-amendment write path is function-only.
   - The bytes of 0001–0031 are untouched.
4. **Money arithmetic.**
   - Admission, spill and cleanup.
   - Cap amendments (baseline capture, revision advance, deltas).
   - The forecast against the effective cap.
   - Setup-cost attribution counted once.
   - The Costs API's exactly-once accounting (A-T11).
5. **Tests.**
   - A-T9, A-T10 (13 race cases) and A-T11, and every §10 race test in the A2 note: are they present,
     and do they assert the requirement?
   - Races use real connections, a bounded `lock_timeout`, and barriers placed as §10 says (start
     barrier before the mutex, never inside a serialized section).
   - Flag any test that would pass without the code it claims to cover.
6. **Deviations D-1..D-8.** Confirm or object to each, with a reason.
7. **Orchestrator rulings B-1..B-5** (LOCK-ORDER §10). Object only on a factual error.

## Output

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a2.md`:
- verdict **ACCEPT** or **FIX-REQUIRED**;
- findings ranked most severe first: `A2R-n — BLOCKING | SHOULD-FIX | NIT`, then `file:line`, a
  reproduction or evidence, and the fix;
- at most 15 findings; put anything beyond that in one line each under "Minor";
- one line per deviation D-1..D-8: agree or object;
- a table of the registry entries that remain;
- validation performed.

Never print environment variables, keys or tokens.

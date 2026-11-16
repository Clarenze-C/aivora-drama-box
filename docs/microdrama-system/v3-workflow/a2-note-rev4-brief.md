# A2 note revision 4 (GLM): fold LOCK-ORDER.md into the A2 design note

Orchestrator: Opus, 16 Nov 2026. Documentation only: no code, no migrations.

The A2 lock order no longer lives in the A2 note. It lives in
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md` v1.1 (normative; read
all of it first). Your job is to make `A2-design-note.md` (same folder) agree with it **by citing
ranks, not by restating the order**, and to close Codex R4 (`codex-a2-r4.md`). Do not change anything
the steps below don't name. R4 closed every other section.

## Steps

1. **N2R4-1 (§2.1 / §2.3 / §5):** apply LOCK-ORDER §6's N2R4-1 text. For `SEASON`, store
   `category_baseline='{}'`, require empty category deltas, and verify its category allocations stay
   zero. Capture the full locked baseline only for spending accounts. Fix every sentence that says
   otherwise (R4 cites A2:150, :422, :465).
2. **§8.1:** replace the whole subsection with a short pointer: the order is LOCK-ORDER.md; this note
   uses its rank names (1, 2a, 2b, 3, 4, 5, 6a, 6b, 6c, 7a, 7b) and rules (LO-1..LO-8). Delete the
   stage 1a–4 table, the "Why this eliminates" paragraph and the "provider-operation family sits outside
   the seven" paragraph (W1 now covers that).
3. **§8.2:** keep one row per transaction. Rewrite each "Locks in order" cell as a rank sequence with
   the concrete keys (e.g. `6b: 451045 {query} → 451046 {all buckets, sorted} → 451047 {all
   allocations, sorted} → 6c: query row → bucket rows (guarded) → 7a → 7b`). Specifically:
   - `verify_invoice_period`: LOCK-ORDER §6 N2R4-2. The plan includes **451047** and multi-key
     blocks for every family.
   - Add a row for **`_verify_invoice`** (`billing.py:412-414`; LO-C3). Its ruling: plan-first
     (451046 + 451048 before the bucket row), or removal if its only caller is a test. Leave the choice
     to the build and say so.
   - provider-op `begin`: V3 per A3 PN8 (`2a/3 SHARE → 5 → 6a → 6c → 7b`); V1 is W1.
   - `resolve_podless_create` and the benchmark: W2 (unproven until the tracer bootstrap).
   - Remove every "outside the seven" or "unconstrained" claim.
4. **New subsection §8.3 "Build additions from LOCK-ORDER"** listing, as A2 build deliverables:
   (a) the lock-order tracer (LOCK-ORDER §7) as the **first** build step, with its bootstrap run on
   `307a81e` before any A2 change and the W2 benchmark table; (b) the SQL-function registry for
   `md_apply_cap_amendment` (LO-C6); (c) ancestry-constrained child-lock queries in A1's
   `lock_scope_track`, `_lock_extension` and `open_gate` (LO-C2); (d) the `_verify_invoice` fix (LO-C3).
   State that K1 / K2 are out of A2's scope (V1-LOCKFIX package).
5. **§10 tests:** add (keep the existing ones):
   - an aggregate-cap amendment, then a child admission using the larger envelope (N2R4-1);
   - multi-bucket invoice verification with reconciliation active, against competing ingestion
     (N2R4-2);
   - a caller holding a child account, then calling `md_apply_cap_amendment`, against a competing
     amendment (LO-C6);
   - `_verify_invoice` against competing ingestion of the same bucket (LO-C3);
   - a mismatched-scope decision command (episode not in the season) is refused before any child lock
     (LO-C2);
   - the tracer is on for the whole unit + integration suite.
6. Bump the note to **v1.5**, and add a changelog row citing R4 + LOCK-ORDER v1.1.

## Rules

- Edit only `A2-design-note.md`. Commit on the current branch (`feat/microdrama-m0-m4`) in
  `/root/AIVORA/drama-box`, staging only that file. Never `git add -A`, never stash, no `rm`.
- Every code citation must be checked at `307a81e` in `/root/AIVORA/drama-box/.scratch/a0d-gateway`
  (read-only there).
- Never print environment variables, keys or tokens.

## Report

Final message: one line per step with the note's new line numbers, then the commit SHA.

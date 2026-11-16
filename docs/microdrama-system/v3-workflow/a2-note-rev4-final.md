Done. A2 note revision 4 complete — documentation only, one file, committed on `feat/microdrama-m0-m4`.

**Report, per step (line numbers in `docs/microdrama-system/v3-workflow/A2-design-note.md`):**

1. **N2R4-1** — §2.1 `:163-165` (zero allocations verified, baseline `'{}'`, full capture spending-only), §2.3 guard-4 SEASON bullet `:434-437`, function prose `:446-447`, SQL capture made conditional `:480-491` (`IF scope_kind='SEASON' → '{}'` ELSE capture), §5 `:884-885`; the three R4-cited contradictions (:150/:422/:465) are gone.
2. **§8.1** — replaced by the LOCK-ORDER.md v1.1 pointer with rank names 1…7b and LO-1..LO-8 `:1042-1053`; stage table, "Why this eliminates" and "outside the seven" paragraphs deleted.
3. **§8.2** — `:1055-1091`, every cell a rank sequence with concrete keys (citations re-verified at `307a81e`; stale `dfe67b9` numbers refreshed, e.g. janitor `:1131`, settle `:1329/:1330`, 451047 `:627`): `verify_invoice_period` `:1069` now plans 451045/46/47/48/50 as multi-key sorted blocks (N2R4-2); new `_verify_invoice` row `:1070` (plan-first 451046+451048 or removal — only caller at `307a81e` is a test, choice left to the build); `resolve_podless_create` + benchmark `:1071` = W2 unproven; provider-op `begin` `:1080` V3 per A3 PN8 (`2a/2b/3 SHARE → 5 → 6a → 6c → 7b`), V1 = W1; cross-season paragraph `:1083-1091` rewritten to ranks.
4. **§8.3** — `:1094-1128`: (a) tracer as **first** build step with the `307a81e` bootstrap and W2 benchmark table `:1098-1111`, (b) `md_apply_cap_amendment` SQL-function registry `:1112`, (c) ancestry-constrained `lock_scope_track`/`_lock_extension`/`open_gate` `:1117`, (d) `_verify_invoice` fix `:1123`; K1/K2 declared out of scope (V1-LOCKFIX) `:1126`.
5. **§10** — preamble tracer-on sentence `:1189-1191`; A-T9 gains the N2R4-1 aggregate-amendment-then-admission and LO-C2 mismatched-scope cases `:1197`; A-T10 gains N2R4-2 multi-bucket/reconciliation-vs-ingestion, LO-C6 caller-held-child-vs-amendment, LO-C3 `_verify_invoice`-vs-ingestion `:1198`.
6. **v1.5 + changelog** — header `:3-22`, citing R4 + LOCK-ORDER v1.1 (v1.4 recorded as the LOCK-ORDER extraction `9a381bf`, no edit to this note).

**Commit: `ed10ee7`** (only `A2-design-note.md` staged; the pre-existing `HANDOFF.md` modification and untracked files left untouched).

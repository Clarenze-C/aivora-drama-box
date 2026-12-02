C1 BRIEF: DONE

Wrote `C1-design-note.md` v0.1, `c1-build-brief.md` and `chains/c1.toml` in `docs/microdrama-system/v3-workflow/`; nothing is committed or launched. The TOML parses and passes the launcher's own assertion.

**Migrations** (tail at `644c96f` is 0084; B6 owns none): C-1 → 0085, C-2 → 0086, C-4 → 0087, C-5 → 0088, C-6 → 0089, C-7 → 0090, C-8 → 0091. Each is its own package; the down path is the repo's forward-only policy.

**Packages and C-T1 map:**
- P0.5: B6 check leftovers, or empty.
- P1–P7: the seven migrations — a, d; P6 (0090) also b and c.
- P8: the `v3_cast` contract family and contract bump — f, h.
- P9: `CastV3Store` — g.
- P10: workflow-aware kinds and typed reference builder/reader — e, c.
- P11: lock builder, lock readers and version-tagged reader — e, b, c, f.
- P12: row records against DDL — a, d.
- P13: lock tracer's C-tail rows — no clause.
- P14: crossing register, consolidated 0084→0091 upgrade, clean-checkout regeneration — a, d, f, h.

**Open rulings** (note §14; the brief builds a default for each, so no package stops):
- OR-1: `v3_cast_documents` has no symbolic migration in the spec. Default: its DDL rides in C-1's file.
- OR-2: CD3 and CD4 have no package. C1 builds neither; I recommend CD3 for C9 and CD4 for C3.
- OR-3: the contract version number stays 2.19.0. A bump rewrites the V2 `$id`s, which breaks the V1/V2 byte-identity clause.
- OR-4: "latest vote" has no order key under a frozen clock. Default: the spec's columns; I recommend adding `vote_seq` to P2's migration.
- OR-5: `provenance_records.basis` and `entitlement` vocabularies are not closed by the spec.
- OR-6: "rights/provenance CHECK plumbing" in the C-8 row. Default: nothing beyond the two queue CHECKs.

**Defaults chosen:**
- The per-candidate parent binding lives in two nullable columns on `reference_versions`, added by C-7.
- "The extended set" is nine kinds: `STYLE` stays admitted and C never writes it.
- C1 grows only the SQL `queue` CHECKs. `QueueName` is embedded in two published V1 schemas, so growing it is C3's.
- No K4 tracer entry: K4 is fixed in code, though LOCK-ORDER §5 still says open. Proposed as a doc erratum.
- `v3_cast_documents` is not added to the tracer's guard set; the row is proposed in the report.
- The four cast document field lists are v0.1; the owning package's note may reshape nested entries before anything is stored.

**Worth ruling early:** OR-1 (before P1) and OR-4 (before P2).

**Checks:** 282 scripted line checks plus path, bare-line and table sweeps, all at `644c96f`. B5's and B6's review files did not exist yet, so the lessons table carries a fallback row for the builder's Step 0.

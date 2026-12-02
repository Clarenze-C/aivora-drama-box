# Codex critique: the C1 design note and build brief (one round, before the build)

The working directory is `/root/AIVORA/drama-box`. It is read only: write nothing except your final message.

C1 is Phase C's first package (records, migrations `C-1`, `C-2`, `C-4..C-8`, the §2.1 mapping, the §2.2 crossing
register, the V3 reference-kind/lock-body/lock-view contracts, `CastV3Store`, V1/V2 byte-identity). Spec §13 marks it
"Critiqued first (migrations + the crossing register)". GLM just drafted:
- `docs/microdrama-system/v3-workflow/C1-design-note.md` v0.1;
- `docs/microdrama-system/v3-workflow/c1-build-brief.md` and `chains/c1.toml`.

Sources of record: `phase-C-spec.md` v0.5 (§2, §2.1, §2.2, §13, C-T1), `DECISIONS.md` "Phase C" (19 Nov operator
rulings) and later entries, `opus-review-phase-C.md`, `LOCK-ORDER.md` v1.4.1. The newest code is in
`.scratch/b5-lock` (or `.scratch/b6-tabs` if present), read only. **Do not re-litigate the accepted spec.**

Critique ONLY:
1. **Migrations:** numbers vs the real tail; each migration applies on a populated V1+V2 database; `C-7` keeps the V1
   invariant (V1 `identity_locks` rows still need `source_episode_id` + `release_package_hash`); no applied
   migration bytes edited; the repo's migration test pattern followed.
2. **The crossing register and the mapping:** complete against §2.1/§2.2 (CD6–CD10); every V1/V2 reader or builder
   that could change behaviour is listed and made workflow-aware; the byte-identity proof is real.
3. **Contracts and `CastV3Store`:** transactions all-or-nothing; LOCK-ORDER rows taken in order; nothing a later
   package (C2–C11) owns pulled into C1, and nothing C2 needs left out.
4. **Buildability:** anchors that don't exist, contradictory instructions, tests that can't be written offline, C-T1
   clauses with no package or test.

Out of scope: style; Phase B code defects (cards); anything the spec defers.

## Output format

EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING] <file> §<section> — what is wrong; what GLM would build or fail to build. Replacement: <exact text>
```

or `FINDINGS: none`. Tags: `[BLOCKING]` = wrong build, stall, data loss or a V1/V2 regression; `[SHOULD-FIX]` = real
but survivable; `[NIT]` = wording. NO-GO only with at least one `[BLOCKING]`. Every finding carries a pasteable
Replacement.

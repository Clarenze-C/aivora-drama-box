# Codex critique: the C2 design note and build brief (one round, before the build)

The working directory is `/root/AIVORA/drama-box`. It is read only: write nothing except your final message.

C2 is Phase C's second package (`derive_pick_items` + the `characters` upsert + the coverage second pass, the
computed dependency closure for A4, the image-volume projection, the cost forecast and the step-4 proposal with both
OC-2 branches, B's panels; gates C-T2 and C-T14a). GLM just drafted:
- `docs/microdrama-system/v3-workflow/C2-design-note.md` v0.1;
- `docs/microdrama-system/v3-workflow/c2-build-brief.md` and `chains/c2.toml`.

Sources of record: `phase-C-spec.md` v0.5 (§3, §4's counts and closure lines, §13, C-T2, C-T14a), `DECISIONS.md`
"Phase C" (19 Nov operator rulings) and later entries, `LOCK-ORDER.md`. The base code is C1's shipped head,
`.scratch/c1-records` (`59c60c7`), read only. **Do not re-litigate the accepted spec.**

Critique ONLY:
1. **Derivation and closure:** complete against §3 and C-T2 (both directions; tiers; §3.1's sheet-view ask; the
   `characters` upsert; the idempotent second pass); the closure matches the §4 edges with no edge table.
2. **Projection, forecast and the step-4 proposal:** the pinned counts match §4; unknown `image_price` ⇒ BLOCKED with
   no estimate; both OC-2 branches call the existing budget commands correctly and a raise beyond the envelope is
   refused; nothing of C9's CAST condition (C-T13d) pulled in.
3. **Transactions and errors:** all-or-nothing writes; LOCK-ORDER rows in order; an error precedence pinned and
   testable for every new reader and command.
4. **Buildability:** anchors that don't exist at `59c60c7`, contradictory instructions, tests that can't be written
   offline, C-T2/C-T14a clauses with no package or test, anything C3–C11 owns pulled into C2, anything C3/C4 needs
   left out.

Out of scope: style; C1 code defects beyond the P0.5 carry-over (follow-ups); anything the spec defers.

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

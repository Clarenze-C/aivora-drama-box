# Codex critique: the B5 build brief and design note v0.5 (one round, before the build)

The working directory is `/root/AIVORA/drama-box`. It is read only: write nothing except your final message.

B5 is Phase B's STORY LOCK package. Spec §11 marks it "critiqued first": the lock transaction and the closure. GLM
builds it from:
- `docs/microdrama-system/v3-workflow/b5-build-brief.md`, just drafted by GLM;
- `docs/microdrama-system/v3-workflow/B5-design-note.md` v0.5.

The note's design (v0.4) already passed three critique rounds. The 14 Nov files are `codex-b5-note-critique.md`,
`codex-b5-note-recritique.md` and `codex-b5-r3.md`, with their rulings. **Do not re-litigate the design.** Do not
repeat a finding those rounds or their rulings already settled.

Critique ONLY:

1. **Brief ↔ sources.** Check that the brief makes GLM build what the sources require:
   - `phase-B-spec.md` v0.7: the B5 row around line 720, B-T7..B-T10, §2.4 and §13 rows;
   - `DECISIONS.md` "Phase B: Opus review rulings" (OB-*) and the 24–25 Nov entries;
   - `LOCK-ORDER.md` v1.4.1;
   - the note.

   Look for:
   - a B-T7..B-T10 clause with no package or no test;
   - a package that contradicts the note or an OB ruling;
   - scope that leaks into B6 or B7, or that leaves out something B6 needs from B5.
2. **The v0.5 edits to the note.** Each must be a fact refresh against B1–B4, and none may change the critiqued design.
   Check each v0.5 change-log line against the code or the brief it cites:
   - code at `.scratch/b3-bible` (read only);
   - B4's accepted brief, `b4-build-brief.md`.
3. **Buildability.** Check for anything that would make a GLM builder:
   - stall: an anchor that doesn't exist, a contradictory instruction, a test that can't be written offline;
   - ship a wrong STORY LOCK transaction: partial commit, a non-idempotent Approve or Revise, a CRITICAL that doesn't
     disable Approve, a stale revision accepted, owner scope missing on `reopen_v3_gate`.
4. **Migration 0084.** Check that the brief's package matches the spec and the note, and follows B1's migration pattern.

Out of scope: style; B1–B4 code defects (they become cards); anything §20 defers.

## Output format

EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING] b5-build-brief.md §<section> — what is wrong; what GLM would build or fail to build. Replacement: <the exact text the brief or note should say>
```

or `FINDINGS: none`.

- **Tags:**
  - `[BLOCKING]` = GLM would build the wrong thing, stall, or ship a defective lock transaction;
  - `[SHOULD-FIX]` = real but survivable;
  - `[NIT]` = wording.
- **Verdict:** NO-GO only when at least one `[BLOCKING]` is listed.
- **Replacement:** every finding carries one, written so it can be pasted.

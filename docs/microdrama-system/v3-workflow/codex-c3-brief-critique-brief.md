# Codex critique: the C3 design note and build brief (one round, before the build)

The working directory is `/root/AIVORA/drama-box`. It is read only: write nothing except your final message.

C3 is Phase C's third package, "Critiqued first" (money, locks; spec §13). It covers:
- the generation runtime: lanes, `cast_v3.generate`, seed persistence per `<pick, gen_seq>`, the `GenerationAdapter`
  wrap, fake-first wiring, the Nano Banana adapter and its live switch;
- the cross-system lock, with fairness, inode pinning and Drama-local recovery admission (OC-C2);
- the GD5 provisional-price exception (OG-3, CD10);
- metering and the provenance write path.

Gates: C-T5, C-T6, C-T14b.

GLM just drafted:
- `docs/microdrama-system/v3-workflow/C3-design-note.md` v0.1;
- `docs/microdrama-system/v3-workflow/c3-build-brief.md` and `chains/c3.toml`.

Sources of record:
- `phase-C-spec.md` v0.5 (§1, §2.2 CD10, §3's price lines, **§5**, §9's write path, §10/§10.1, §13, C-T5, C-T6,
  C-T14b);
- `DECISIONS.md` "Phase C" (19 Nov operator rulings, incl. OC-C2, OG-3) and later entries (4 Dec 19:35Z: C2's
  rulings);
- `LOCK-ORDER.md`.

The base code is C2's head in `.scratch/c2-items` (the SHA the note records), read only. **Do not re-litigate the
accepted spec.**

Critique ONLY:
1. **The lock and recovery admission:** C-T5 and C-T6 are fully provable offline, and every case of spec §5 is
   covered:
   - busy, missing or unreadable, inode mismatch;
   - holder death after publication and before submit;
   - `NOT_FOUND` versus running/unknown on reconciliation;
   - re-publication before a resubmit;
   - fairness bounds stopping submissions but never releasing protection;
   - the hold span from submit through final poll.

   No test can touch the real ARISA lock file or anything under `/root/AIVORA/arisa/`.
2. **Money:**
   - nothing paid before the setup approval;
   - admission in phase-A §5.2 order;
   - reservations on `step_04` / `SEASON_SETUP` in OR-C2-3's category;
   - re-rolls counted;
   - the GD5 quote admits only the pilot initial batch, and re-roll / generate-next refuse typed;
   - the live switch is fail-closed and never zero-priced;
   - no live or paid call anywhere in the build.
3. **Seeds and caching:** seed and immutable inputs persisted once per `<pick, gen_seq>`; retries, polls,
   reconciliation and restart retain them; the `cache_key` guard is never weakened.
4. **Transactions and errors:**
   - all-or-nothing writes;
   - LOCK-ORDER rows in order;
   - an error precedence pinned and testable for every new reader, command and job outcome;
   - any migration is numbered after the tail, justified, and never edits applied bytes.
5. **Buildability:**
   - anchors that don't exist at the recorded C2 SHA;
   - contradictory instructions;
   - tests that can't be written offline, or multi-process tests with no deadline;
   - C-T5/C-T6/C-T14b clauses with no package or test;
   - anything C4–C11 owns pulled into C3;
   - anything C4 needs from C3 left out.

Out of scope: style; C2 code defects beyond the P0.5 carry-over (follow-ups); anything the spec defers (the
ARISA-side protocol).

## Output format

EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING] <file> §<section> — what is wrong; what GLM would build or fail to build. Replacement: <exact text>
```

or `FINDINGS: none`. Tags:
- `[BLOCKING]` = wrong build, stall, money spent or admitted wrongly, data loss, an ARISA interference path, or a
  V1/V2 regression;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = wording.

NO-GO only with at least one `[BLOCKING]`. Every finding carries a pasteable Replacement.

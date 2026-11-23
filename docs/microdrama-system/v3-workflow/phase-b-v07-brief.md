# Phase B spec v0.7 (GLM): apply the Opus review and the operator's rulings

Orchestrator: Opus, 22 Nov 2026. This is a docs-only job. It follows the same pattern as `phase-c-v05-brief.md`.

## Inputs

All of them are in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`.
- **`opus-review-phase-B.md`**: Opus's review of `phase-B-spec.md` v0.6. Its top line must be `OPUS REVIEW B: DONE`.
- **`DECISIONS.md`**, section "Phase B: Opus review rulings (operator, 22 Nov)": the operator's rulings on OB-12…OB-16.
- **Cross-phase requests addressed to phase B**, from the "Cross-phase requests" sections of `phase-c-v05-REPORT.md`,
  `phase-e-v05-REPORT.md`, `phase-f-v05-REPORT.md` and `phase-g-v05-REPORT.md`. OB-8 and OB-17 already confirm two of them.
- Code baseline for any line references you fix: `git -C /root/AIVORA/drama-box/.scratch/v3-integrate2 show 9757d42:<path>`.
  A build may be working in that tree, so never read its working files.

## Do

1. **BLOCKING and SHOULD findings (OB-1…OB-11, OB-17):** apply every one to `phase-B-spec.md`, using the finding's exact
   replacement text. If a finding gives no exact text, make the smallest edit that satisfies it and list it under
   "Judgment calls".
2. **CUT and OPERATOR findings:** apply each one exactly as the operator ruled. That means OB-12 (a), OB-13 (a), OB-14 (a),
   OB-15 **(b) keep**, and OB-16 (a). Use the text of the chosen option. If a ruling makes another finding moot or changes
   its text, follow the ruling and say so in the report.
3. **Deferrals** (OB-12 → B7, OB-14):
   - remove them from B's packages, tests and acceptance mapping;
   - list them in a new section, "Deferred after the pilot", naming the package that will own each one.
4. **Design notes:** `B1-design-note.md` and `B5-design-note.md` may change **only** where a finding or ruling names them,
   for example B1 §8 rows or B5 §5. Keep each note's version header current: bump it and cite this job.
5. **LOCK-ORDER.md** (v1.4, accepted) may change only to add the §3 guard row that OB-2's fix names (`v3_story_documents`,
   `v3_episode_story_bindings`, guard L27 of the owning season), plus any rank row OB-1's fix pins. Add a version row
   `1.4.1 | 22 Nov 2026 | Phase B v0.7: OB-1/OB-2 rows`. Change nothing else in it.
6. **SPEC-v3.md** may change only in §15's post-pilot deferral paragraph: add B7 (OB-12) beside F11.
7. **Status header:** update it to **v0.7**: "Opus review applied (`opus-review-phase-B.md`) with the operator's 22 Nov
   rulings (DECISIONS, "Phase B"); no further Codex round (round budget)". Add a finding map: ID → section changed.
8. **Cross-references:** check that every one you touched still resolves (section numbers, ids, B-T numbers).
9. **Cross-phase requests:** list in the report every change a finding asks of another phase (A, C, D, E, F, G). Don't
   edit other phases' specs.
10. **Report:** write `phase-b-v07-REPORT.md`, containing:
    - each finding (and each folded-in cross-phase request), marked applied or skipped, with the section it changed;
    - the judgment calls;
    - the deferrals;
    - the cross-phase requests;
    - a one-paragraph **"Build readiness"**: the package order B1→B6, B's migration range (OB-5), and anything a B1
      builder must know that the spec now pins.

    Its top line when done: `PHASE B v0.7: DONE`.

## Rules

- Edit only what steps 1–7 allow, and write only the report.
- **Do not commit**: the orchestrator commits on accept.
- No code, no tests, no `rm`, no stash. Never print environment variables, keys or tokens.
- Read by range: grep for headings, then read only the sections you need.
- **Final message:** the counts of findings applied and skipped, then the report path.

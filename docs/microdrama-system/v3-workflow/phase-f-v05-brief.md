# Phase F spec v0.5 (GLM): apply the Opus review

Orchestrator: Opus, 18 Nov 2026. This is a docs-only job.

**Input:** `opus-review-phase-F.md`, whose top line must be `OPUS REVIEW F: DONE`. It is the Opus
round-3 check of `phase-F-spec.md` v0.4 and replaces a Codex r3. Both files are in
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`.

## Do

1. Apply every **BLOCKING** and **SHOULD** finding to `phase-F-spec.md`, using the finding's exact
   replacement text. If a finding gives no exact text, make the smallest edit that satisfies it, and
   list it under "Judgment calls".
2. **Do not apply CUT or OPERATOR findings.** Copy them, with their options, into the report for the
   operator.
3. Update the status header to **v0.5**: "Opus round-3 review applied (`opus-review-phase-F.md`); no
   further Codex round (round budget)". Add a finding map: ID → section changed.
4. Check the cross-references you touched (section numbers, PF-/O- ids) still resolve.
5. Write the report `phase-f-v05-REPORT.md`, containing:
   - each finding, marked applied or skipped, with the section it changed;
   - the judgment calls;
   - the CUT and OPERATOR list.

   Its top line when done: `PHASE F v0.5: DONE`.

## Rules

- Edit only `phase-F-spec.md`, and write only the report.
- **Do not commit**: the orchestrator commits on accept.
- No code, no tests, no `rm`, no stash. Never print environment variables, keys or tokens.
- **Final message:** the counts of findings applied and skipped, then the report path.

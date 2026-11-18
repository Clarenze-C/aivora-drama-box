# Phase @P@ spec v0.5 (GLM): apply the Opus review and the operator's rulings

Orchestrator: Opus, 18 Nov 2026. This is a docs-only job. (Template: the chain script substitutes
the phase into it.)

## Inputs

Both are in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:
- **`opus-review-phase-@P@.md`**: Opus's review of `phase-@P@-spec.md` v0.4. Its top line must be
  `OPUS REVIEW @P@: DONE`.
- **`DECISIONS.md`**, section "Opus spec reviews: scope cuts and decisions (operator, 18 Nov)": the
  operator's rulings on that review's CUT and OPERATOR findings.

## Do

1. **BLOCKING and SHOULD findings:** apply every one to `phase-@P@-spec.md`, using the finding's
   exact replacement text. If a finding gives no exact text, make the smallest edit that satisfies
   it, and list it under "Judgment calls".
2. **CUT and OPERATOR findings:** apply each one exactly as the operator ruled, using the text of
   the option they chose. If a ruling makes another finding moot or changes its text, follow the
   ruling and say so in the report.
3. **Deferrals** (anything ruled "after the pilot" or moved to a post-pilot package):
   - remove it from this phase's packages, tests and acceptance mapping;
   - list it in a new section, "Deferred after the pilot", with the package that will own it.
4. **SPEC-v3.md** may change only where `DECISIONS.md` names an edit for this phase, such as a
   §15 ledger row for a deferral, a §4.7 wording change or a §16.3 row. No other file except this
   spec may change.
5. **Status header:** update it to **v0.5**: "Opus review applied (`opus-review-phase-@P@.md`) with
   the operator's 18 Nov rulings; no further Codex round (round budget)". Add a finding map: ID →
   section changed.
6. **Cross-references:** check that every one you touched still resolves (section numbers, ids).
7. **Cross-phase requests:** list in the report every change a finding asks of another phase (A
   packages, B, C or D). Do not edit other phases' specs.
8. **Report:** write `phase-@p@-v05-REPORT.md`, containing:
   - each finding, marked applied or skipped, with the section it changed;
   - the judgment calls;
   - the deferrals;
   - the cross-phase requests.

   Its top line when done: `PHASE @P@ v0.5: DONE`.

## Rules

- Edit only what steps 1–5 allow, and write only the report.
- **Do not commit**: the orchestrator commits on accept.
- No code, no tests, no `rm`, no stash. Never print environment variables, keys or tokens.
- **Final message:** the counts of findings applied and skipped, then the report path.

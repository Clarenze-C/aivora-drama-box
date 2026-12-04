# Apply the Codex critique to the C3 note and brief (doc job, no code; one round)

Orchestrator: Opus, 4 Dec 2026. **You write no code, launch nothing and commit nothing.**

## Inputs (all in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`)

`codex-c3-brief-critique.md` (the critique); `C3-design-note.md` v0.1, `c3-build-brief.md`, `chains/c3.toml`.

## Opus standing ruling for this round

- **Accept and apply** every `[BLOCKING]` and `[SHOULD-FIX]` finding using its Replacement (adapt wording only to
  fit), **unless** it:
  1. contradicts `phase-C-spec.md` v0.5, a "Phase C" operator ruling in `DECISIONS.md`, or `LOCK-ORDER.md` —
     reject it, citing the line;
  2. pulls in C4–C11 scope or something the spec defers — reject it, citing the line;
  3. requires a design choice the spec leaves open — do NOT apply it; list it under `NEEDS RULING` with the
     options and your recommendation.
- **Safety is never loosened:** reject any finding that would let a test or the build open, lock or stat the real
  ARISA lock file or anything under `/root/AIVORA/arisa/`, make a live or paid call, or enable the live switch by
  default. Keep the brief's Safety section intact.
- Fact corrections (anchors, migration numbers, missing readers in the crossing register, missing tests) are always
  applied.
- `[NIT]`: apply if it's a one-line wording fix; otherwise skip.
- Keep `chains/c3.toml` consistent; check it parses: `python3 -c "import tomllib;tomllib.load(open('chains/c3.toml','rb'))"`.
- Bump the note to v0.2 with a dated `critique applied` change-log line.

## Final message (replaces `c3-brief-draft-final.md`)

First line: `C3 BRIEF: DONE` when nothing is under NEEDS RULING, otherwise `C3 BRIEF: NEEDS RULING`. Then, in under
25 lines: each finding → APPLIED / REJECTED (reason + cited line) / NEEDS RULING (options + recommendation); the final
package list with the C-T5, C-T6 and C-T14b mapping.

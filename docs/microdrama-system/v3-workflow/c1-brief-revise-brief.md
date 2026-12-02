# Apply the Codex critique to the C1 note and brief (doc job, no code; one round)

Orchestrator: Opus, 28 Nov 2026. **You write no code, launch nothing and commit nothing.**

## Inputs (all in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`)

`codex-c1-brief-critique.md` (the critique); `C1-design-note.md` v0.1, `c1-build-brief.md`, `chains/c1.toml`.

## Opus standing ruling for this round

- **Accept and apply** every `[BLOCKING]` and `[SHOULD-FIX]` finding using its Replacement (adapt wording only to
  fit), **unless** it:
  1. contradicts `phase-C-spec.md` v0.5, a "Phase C" operator ruling in `DECISIONS.md`, or `LOCK-ORDER.md` v1.4.1 —
     reject it, citing the line;
  2. pulls in C2–C11 scope or something the spec defers — reject it, citing the line;
  3. requires a design choice the spec leaves open — do NOT apply it; list it under `NEEDS RULING` with the
     options and your recommendation.
- Fact corrections (anchors, migration numbers, missing readers in the crossing register, missing tests) are always
  applied.
- `[NIT]`: apply if it's a one-line wording fix; otherwise skip.
- Keep `chains/c1.toml` consistent; check it parses: `python3 -c "import tomllib;tomllib.load(open('chains/c1.toml','rb'))"`.
- Bump the note to v0.2 with a dated `critique applied` change-log line.

## Final message (replaces `c1-brief-draft-final.md`)

First line: `C1 BRIEF: DONE` when nothing is under NEEDS RULING, otherwise `C1 BRIEF: NEEDS RULING`. Then, in under
25 lines: each finding → APPLIED / REJECTED (reason + cited line) / NEEDS RULING (options + recommendation); the final
package list with the C-T1 mapping.

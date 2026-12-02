# Apply the Codex critique to the B5 brief (doc job, no code; one round)

Orchestrator: Opus, 25 Nov 2026. **You write no code, launch nothing and commit nothing.**

## Inputs

All paths are in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:
- `codex-b5-brief-critique.md`: Codex's critique;
- `b5-build-brief.md` and `B5-design-note.md` v0.5: the files it critiques;
- `chains/b5.toml`.

## Opus standing ruling for this round

- **Accept and apply** every `[BLOCKING]` and `[SHOULD-FIX]` finding, using its Replacement text (adapt the wording
  only to fit), **unless** it does one of the following:
  1. contradicts `phase-B-spec.md` v0.7, an OB ruling in `DECISIONS.md`, or `LOCK-ORDER.md` v1.4.1. Then reject it,
     citing the line it contradicts.
  2. changes the critiqued design in `B5-design-note.md`: the lock transaction, the closure, the season critic, the
     demand list, the bindings or the tier revalidation. Then do NOT apply it: list it under `NEEDS RULING`, with the
     finding, the options and your recommendation.
  3. pulls in B6 or B7 scope, or something §20 defers. Then reject it, citing the line.
- **`[NIT]`:** apply it if it's a one-line wording fix; otherwise skip it.
- Keep `chains/b5.toml` consistent with any brief change. Check it parses:
  `python3 -c "import tomllib;tomllib.load(open('chains/b5.toml','rb'))"`.
- Append a dated `v0.5 critique applied` line to the note's change log if you changed the note.

## Final message

It replaces `b5-brief-draft-final.md`.

- **First line:**
  - `B5 BRIEF: DONE` when nothing is under NEEDS RULING;
  - otherwise `B5 BRIEF: NEEDS RULING`.
- **Then, in under 25 lines:**
  - each finding → APPLIED / REJECTED (one-line reason with a cited line) / NEEDS RULING (options + recommendation);
  - the final package list with the B-T7..B-T10 mapping.

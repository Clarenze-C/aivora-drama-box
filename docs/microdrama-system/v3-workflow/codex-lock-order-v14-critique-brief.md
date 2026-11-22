# Codex critique: LOCK-ORDER v1.4 draft (one round)

Read-only. Target: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md` (GLM wrote it; you did not).
Base: `LOCK-ORDER.md` v1.3 beside it, which your earlier critique (`codex-lock-order-critique.md`) shaped. Code: worktree
`/root/AIVORA/drama-box/.scratch/v3-integrate` (`d62705e`, A4+A5+A6a+A6b merged), package `microdrama/src/microdrama/`.

The draft merges phase-E §10.1, phase-F §7.6, phase-G leaf rows and the A4/A6a/A6b build proposals into v1.3.

## Attack it

- A rank order that can deadlock: two transactions in the code, or specified in E/F/G, that take two locks in opposite order.
- A proposed row that's missing, misplaced, or contradicts its source.
- A claim about where the code takes a lock that the code doesn't support (cite file:line).
- An `## Open conflicts` recommendation that is wrong.
- Rules LO-* or the waivers broken by the new rows.

## Output

```
VERDICT: GO | NO-GO
FINDINGS:
- [BLOCKING] <section/row> — what is wrong; the deadlock or contradiction; file:line where relevant
- [SHOULD-FIX] ...
- [NIT] ...
```

NO-GO only with at least one BLOCKING. One line per finding.

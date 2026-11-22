# Draft LOCK-ORDER v1.4 (doc job, no code)

Orchestrator: Opus, 21 Nov 2026 (GLM weekend driver). `LOCK-ORDER.md` is v1.3 (17 Nov). Since then, several specs and builds
proposed rows for it. You merge them into **one draft**: `LOCK-ORDER-v1.4-draft.md`, beside it. **Don't edit `LOCK-ORDER.md`;**
the draft replaces it only after a Codex critique and the orchestrator's accept. Write no code, launch nothing, commit nothing.

## Sources (grep first; read by range)

- `LOCK-ORDER.md` v1.3 (the base: ranked table, rules LO-*, guards, leaf families, waivers, version table) and `lock-factmap.md`.
- `phase-E-spec.md` §10.1 (transactions and lock ranks, OE-1); `phase-F-spec.md` §7.6; `phase-G-spec.md`'s leaf rows (grep
  `leaf`, `rank`, `LOCK-ORDER`).
- Build proposals: `grep -n "LOCK-ORDER v1.4\|lock row\|LOCK-ORDER" *-REPORT.md`, at least `a4-build-REPORT.md`,
  `a6b-build-REPORT.md` §"LOCK-ORDER v1.4 proposals" and `a6a-build-REPORT.md`.
- `phase-c-v05-REPORT.md` (its cross-phase "LOCK-ORDER ruling" request) and `DECISIONS.md` rulings on lock order.
- The merged code to check claims against: worktree `/root/AIVORA/drama-box/.scratch/v3-integrate` (`d62705e`),
  `microdrama/src/microdrama/`.

## Write

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md`: the full document (not a diff), v1.4,
with:
- every proposed row placed at a rank, with its source cited (spec §, or report section), and where the merged code takes
  that lock (file:line);
- conflicts between sources, or between a source and the code, listed under `## Open conflicts`, each with both options and
  your recommendation; don't silently pick one;
- the version table row: `v1.4 | 21 Nov 2026 | DRAFT (GLM): merges E §10.1, F §7.6, G leaf rows, A4/A6a/A6b proposals`.

Final message: first line `LOCK-ORDER v1.4 DRAFT: DONE` (or `BLOCKED` plus why), then rows added, conflicts found, in under
15 lines.

# Codex critique: the v3 global lock order (one round)

Read-only. Target: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md` v1.0
(Opus wrote it; you did not). Facts it rests on: `lock-factmap.md` beside it. Code: worktree
`/root/AIVORA/drama-box/.scratch/a0d-gateway` (`307a81e`), package `microdrama/src/microdrama/`.

Context: your A2 rounds R1–R4 (`codex-a2-note-critique.md`, `codex-a2-note-recritique.md`,
`codex-a2-r3.md`, `codex-a2-r4.md`) kept finding lock-order defects because the order was restated
per section. LOCK-ORDER.md replaces A2 §8.1 with one ranked table, rules LO-1..LO-8, guards, leaf
families, waivers W1–W4, rulings on N2R4-1/2/3, and a test-suite tracer.

## Attack it

1. **Cycles.** Find any two transactions, either in code at `307a81e` or proposed in
   `A1-design-note.md` §9, `A2-design-note.md` §3–§5/§8.2, `A3-design-note.md` §7 or
   `A6b-design-note.md` §8, that can still wait on each other in a cycle when they follow this file.
   Name both paths, the locks and the interleaving.
2. **Guards (§3).** For each guarded lock, find any acquirer at `307a81e` that takes it without the
   guard.
3. **Waivers (§5).** Is each "why no cycle" argument true? Is each condition checkable as stated?
4. **Rulings (§6).** Do they close N2R4-1/2/3 as you specified them?
5. **Tracer (§7).** Name only the failure modes where a real violation passes the tracer silently
   and matters. Skip general robustness.

Out of scope: style, wording, anything outside lock order and the three R4 findings.

## Output

- Read-only. Final message at most about 120 lines.
- Findings `LO-C1`…, each with severity (BLOCKING / SHOULD-FIX), evidence (`file:line`), and a
  concrete replacement.
- Verdict: **ACCEPT** / **FIX-REQUIRED**. There is one round: the orchestrator rules on what you find.

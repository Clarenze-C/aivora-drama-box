# Lock-domain fact map (GLM-Flash swarm): input for the A2 global lock order

Orchestrator: Opus, 16 Nov 2026. Four review rounds on the A2 design note each fixed one lock-order
cycle and opened another. The orchestrator will design ONE global lock order. You collect the facts.
**Facts only: no recommendations, no proposed order.** Cite every claim as `file:line` (code) or
`file §section` (docs). If a doc claims something you could not confirm in code, mark it `UNVERIFIED`.

## Sources (all absolute paths)

Docs, in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:
- `A2-design-note.md` (current note), `phase-A-spec.md` (§ on A2, serialisation, locks, budgets),
  `SPEC-v3.md` §10.2, §12.3, §12.6
- Review lineage: `codex-a2-note-critique.md`, `codex-a2-note-recritique.md`, `codex-a2-r3.md`,
  `codex-a2-r4.md`; rulings `a2-critique-rulings.md`, `a2-recritique-rulings.md`
- `A1-design-note.md` (its open questions OQ-2, OQ-3, OQ-5 parked for A2)
- `A3-design-note.md` (paid-operation lock order, fence, cancel), `A6b-design-note.md` (try-lock singleton)
- `codex-a3-r3.md`, `codex-a3-r4.md`, `codex-a3-r5.md` (only their lock-order findings)

Code: worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway` (branch `feat/a0d-gateway`, `307a81e`;
read-only, do not commit or edit there). Search the microdrama Python package and migrations for:
`pg_advisory_xact_lock`, `pg_advisory_lock`, `pg_try_advisory`, `FOR UPDATE`, `FOR NO KEY UPDATE`,
`FOR SHARE`, `LOCK TABLE`, `SERIALIZABLE`, `flock`, `fcntl`, `threading.Lock`, `asyncio.Lock`, and any
helper that wraps them (e.g. in `budget/service.py`, `rendering/leases.py`, jobs, amendment, gates).

## Output

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/lock-factmap.md`, at most ~400 lines:

1. **Lock inventory** (table): id you assign (L1, L2…), kind (row lock / advisory xact / advisory
   session / table / flock / in-process), key or row identity, held for (transaction / session /
   process), defined at (`file:line` or note §), exists in code today (yes/no).
2. **Acquisition paths** (table): entry point (code function `file:line`, or the note's named
   operation), and the ordered lock sequence it takes, e.g. `L3 → L1 → L7`. Cover existing code AND every
   path the A1/A2/A3/A6b notes propose. Include paths that hold a lock while calling into another
   component that takes more locks.
3. **Order conflicts** (table): every pair X/Y where one path takes X→Y and another Y→X, naming both
   paths.
4. **Review findings on locks** (table): finding id, source file, one-line quote of the claim, the
   paths/locks it concerns, and its status in the latest round (closed / open / new in R4). Include
   all three open R4 blockers (baseline capture rejects SEASON amendments; invoice verification omits
   451047; Stage-2 order reversed), and explain what `451047` is (quote its definition).
5. **A1 OQ-2, OQ-3, OQ-5**: quote each in full.
6. **Package touch map** (table) for A3, A4, A5, A6a, A6b, A6c: declared dependencies in
   `phase-A-spec.md`, and which locks from the inventory each package takes or relies on.
   Mark "none found" when a package takes no locks.

## Rules

- Read-only everywhere except writing the output file above. No `rm`, no git commands that write.
- Never print environment variables, keys or tokens.
- Final message: the output path and one line per section with its row count.

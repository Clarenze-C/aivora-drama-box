LOCK-ORDER v1.4 DRAFT: DONE
`LOCK-ORDER-v1.4-draft.md` (313 lines) written beside v1.3; `LOCK-ORDER.md` untouched, nothing committed, no code written.

**Rows added** (all with source + code cite at `d62705e` where built):
- §2 rank 0: L16 singleton confirmed built (`scheduling/service.py:45,188`); A6b rows 1–7 recorded as conformant, no new §2 row (verified: no `FOR UPDATE` in the scheduler).
- §2 rank 4: C cast tail (7 tables, phase-C §10.1(c)/OC-5 — not yet built) + A4 apply chain (`core/v3_amendments.py:765–783`) + A4 evidence inserts (inserts-only).
- §3: F tables guarded by L27 (phase-F §7.6/OF-2) and E CURRENT rows guarded by the rank-4 episodes row (phase-E §10.1/OE-1); §3.1 records E's and F's transaction shapes verbatim.
- §4: L2 leaf extended with A6a notification intents/attempts (tracer LEAF at `tests/lock_tracer.py:151-153`); new G `v3_ops_documents` leaf + `g.quota_pause` tick.
- §5: K1/K1b/K2/K3 marked **fixed** — V1-LOCKFIX is in `d62705e` (registry entries removed at `3b5cb33`), which also satisfies C §10.1(d)'s condition.
- §8: exact row `v1.4 | 21 Nov 2026 | DRAFT (GLM): merges E §10.1, F §7.6, G leaf rows, A4/A6a/A6b proposals`.

**Open conflicts (5, each with both options + recommendation):** A4's platform_posts row vs the existing rank-4 slot (recommend fold); A4's insert-only tables as §2 rows vs LO-6 precedent (recommend keep, annotated); C tail vs platform_posts position — unforced, no transaction takes both (recommend after posts); E's episodes-guard vs F's season-guard asymmetry (recommend keep both); G rows now vs at G1 (recommend now). DECISIONS.md checked: no lock-order rulings there.

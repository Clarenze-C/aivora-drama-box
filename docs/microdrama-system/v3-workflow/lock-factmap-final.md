Done. Output: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/lock-factmap.md` (195 lines).

- **1. Lock inventory** — 39 rows (L1–L39): 15 advisory sites in code today (migrator, outbox, session helper/first-boot, tag-0 pair, seed-0 pair, 451045–451051), row locks by table family, 2 in-process locks, and 4 not-built proposals (scheduler two-int singleton, `season_budget_mutex`, worker name lock, Nano Banana inode lock).
- **2. Acquisition paths** — 29 rows: 19 existing code paths (P1–P19) + 10 note-proposed paths (PN1–PN10) across A1/A2/A3/A6b.
- **3. Order conflicts** — 8 rows (C1–C8): the live `#6→#7→#6` ingestion cycle, verification's 451050→fresh-451045/46 inner ingest, settle's child-before-parent, the stage-2 `pod_leases`↔`provider_operations` reversal, job-vs-track handover, V1-vs-V3 begin ordering, expiry's cross-season mutex defect, and the shared 451050 seed keyspaces.
- **4. Review findings on locks** — 17 rows: the A2 lineage N2-1→N2R4-3 with latest statuses (three open R4 items: N2R4-1 baseline-vs-SEASON, N2R4-2 plan omits 451047, N2R4-3 stage-2 reversal), A1/A3 handover findings, plus one UNVERIFIED doc claim — A3 §7 calls the budget sites `pg_try_advisory_xact_lock`, but at `307a81e` they are blocking `pg_advisory_xact_lock` (`budget/service.py:627,745,777`). §4 also quotes 451047's definition (`service.py:626-633`).
- **5. A1 OQ-2/OQ-3/OQ-5** — 3 full quotes with resolutions and their lock-order relevance.
- **6. Package touch map** — 6 rows (A3, A4, A5, A6a, A6b, A6c): declared deps from phase-A §10 plus locks each takes/relies on; A5 marked "none found".

Code was read only in the pinned worktree (read-only, nothing committed); the only file written is the fact map itself.

B2 BRIEF: DONE

- `v3-workflow/b2-build-brief.md` (336 lines, `b1-build-brief.md`'s shape) and `v3-workflow/chains/b2.toml` (parses; verify list/order byte-equivalent to b1, marker `B2: ALL PACKAGES DONE`, `tests/integration/v3 tests/contract` last, basetemps `b2-chain-verify-*`, `size = "L"`, no `review_not_before`).
- **P0** design note `B2-design-note.md` (main checkout, not committed, "with the diff", no critique): pins the OB-1 seam, LOCK handler, intake/Mode A.
- **P1** `create_v3_season_in` extraction (OB-6) + `submit_v3_intake` + Mode A refusal → B-T3: Mode A before any write; fresh idea = new season (OB-14).
- **P2** D5 seam primitives: `CompletedInTransaction` + `JobService.finish_in`, v1.4 chain, stub crash mechanics → B-T3: finished-exactly-once mechanics.
- **P3** proposal prompt (`prompt_ref` pin) + `story_v3.propose` handler + PB-16 screening projection + `IDEA → PROPOSED` (OB-7) + completion/`open_gate` → B-T3: Mode B 2–3 proposals, C-M15 count refusal, PB-2 replacement retry, PB5-3 initial-vs-Revise, **PB5-2 commit-boundary crash case as an explicit test**.
- **P4** LOCK handler (Approve/Revise/Reject, PB-11 blocker placement, bible enqueue) → B-T3: stale binding, idempotent replay, C-N3 regeneration, Reject semantics.
- **P5** `reopen_v3_gate` LOCK gate (PB5-1 guards, PB-14 re-entry) → B-T3: re-entry clauses.
- **P6** B-T3 end-to-end + V1-unchanged sweep.
- Readiness points split: (1)/(3)/(4-IDEA→PROPOSED)/(5) are B2's; (2)/(7) B1-shipped, (6) B5, (9) B4, (8) B1's gate — all listed under "Not in B2" with B3/B4/B5/B6/B7 package rows. Migrations: none (NEEDS RULING if one seems needed). Anchor drift at `3a15518` pre-recorded (runtime `:412`→`:349/:418`, jobs `finish :1066`→`:1087`, inner action `:1047`).

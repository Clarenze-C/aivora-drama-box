`B4: ALL PACKAGES DONE` — head `8ebf1c8` on `feat/b4-episode`, worktree clean, nothing pushed, merged or amended. The report (`b4-build-REPORT.md`, with the marker on line 3) and the design note (v1.0) are in the main checkout's `v3-workflow/`, uncommitted as instructed.

**Packages**
- **P0 — the design note** (not committed): `B4-design-note.md`, written before any code and updated before every commit.
- **P0.5 — B2 carry-over** `0c9657e`: the five open B2 findings, each red on a pristine export of `46637e0` and green; 26 new tests.
- **P0.6 — B3 carry-over** `80801db`: the three open B3 findings, each red and green; 8 new tests.
- **P1 — pins, prompts, mocks** `d536f77`: three optional pins stamped on B3's continuation; three versioned prompts registered `owner_package='B4'` in all three compositions; the lane's three mock outputs; 19 new tests.
- **P2 — assembly, continuity, read phase** `9397761`: the wire becomes a sealed pack by key, every demand id through the one minter, `derive_continuity` with mutation-sensitivity proofs, fact 14's same-version rule; 128 new tests.
- **P3 — deterministic episode critic** `b9cb6d9`: phase-B §6.1 as 13 rule families over real records, pure and fail closed; 54 new tests.
- **P4 — handler, completion, round-1 continuation, retry, lane** `4e16eda`: the attempt loop, `complete_episode` through the seam with no #4, the replacement factory in both compositions, lane registration; 37 + 3 new tests.
- **P5 — the join** `9a0c476`: the round carrier on `PlanEpisodeStepInput`, the member ledger, the fail-closed rule, `next_critic_round`; 42 + 1 new tests.
- **P6 — LLM critic behind the switch** `3e0e9a5`: `Settings.v3_episode_critic`, off by default and read from `MICRODRAMA_V3_EPISODE_CRITIC`; one critic call per content attempt when on; 11 new tests.
- **P7 — B-T5** `2c58609` (test-only): the restricted planning role's fixtures, grants and REVOKE, controls, probe and source scan; whole seasons of 20 and 30 episodes planned under the role; 15 new tests.
- **P8 — end to end and the clause maps** `8ebf1c8` (test-only): the staging app's routes and the staging worker's two calls carry a season to exactly one `story_v3.season_critic`; switch off and on; restart after every cycle; reconciler on each B4 call kind; `B_T5_CLAUSES` / `B_T6_CLAUSES` with the split; 11 new tests.

**Final test counts on `8ebf1c8`**
- `tests/unit` 3,481 · `tests/integration/pipeline` 53 · `tests/integration/v3` 1,219 · `tests/contract` 506 — **5,259 passed, 0 failed** in 43 batches.
- Insurance beyond the brief's list: the five other `tests/integration/*` directories, **336 passed**.
- **Everything: 5,595 passed, 0 failed**, no batch overran, no skips.
- `make lint` passes; `make contracts-check` is 146 / 118 / 190, unchanged; the migration tail is 0080–0083, none added.
- Not run, per the brief: `make check`, `make pilot`, `make v3-pilot`.

**For your eye**
- **P7 and P8 have no red by nature**, since they change no production code. Each is green on a pristine export of the previous head, and a mutation knob turns 9 of P7's and 7 of P8's cases red.
- **Session 3's P8 failure was a test-construction trap, not a product defect.** The offline world mints sequential ids, so two composed worlds over one database collide on `jobs_pkey`. The switch test is now two cases, each with its own database.
- **Pending rulings (four, with the proposed DDL in the report):**
  - the production planning role;
  - what "checks EN" does on a mismatch;
  - the episode critic's model role (Opus by default);
  - the light-state table.
- **Findings recorded, not fixed (seven):**
  - A0's refusal map has no provider reason.
  - A frozen-schema refusal names no field in the repair note.
  - A prop re-invented under a new key is invisible to the assembly.
  - A prompt-version bump mid-season splits a season across versions.
  - A stale-cancelled episode job has no Retry path.
  - A pinless job's Retry repeats the failure.
  - The sequential-id trap above.
- **LOCK-ORDER proposals: none.**

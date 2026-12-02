B4 BRIEF: DONE
Both files are written and uncommitted: `v3-workflow/b4-build-brief.md` (818 lines) and `v3-workflow/chains/b4.toml`. The TOML parses and passes the `pkg-next.sh` assertions; its verify list matches b3 in order, with `tests/integration/v3 tests/contract` last.

**Packages** (nine commits, one each; P0 is the design note, not committed):
- **P0.5** B2 carry-over: five fixes with red-then-green tests, including the admission-seam fix in `llm/step.py`.
- **P1** three pins on `PlanEpisodeStepInput`, the architect, translation and episode-critic prompts, the mocks.
- **P2** pack assembly and continuity state — B-T6-f (runtime band, recap, CTA limits).
- **P3** the deterministic episode critic.
- **P4** the `plan_episode` handler, completion through the seam, replacement retry — B-T6 a, b, c, d, e, l, m.
- **P5** the episode-continuation join — B-T6 i, j, k (never tested before; B2's and B3's joins are single-member).
- **P6** the LLM episode critic behind the switch — B-T6-g (B4 only).
- **P7** the restricted planning role — every B-T5 clause (20 and 30 episodes under the role, negative controls, no statement capture).
- **P8** B-T5 and B-T6 end to end — B-T6-h (the OB-3 oracle over every call kind).

**Open items for you:**
1. **B3's fix-round lessons are missing.** B3's fix was still running, so `FIX1_FINAL.md` and `CHECK.md` don't exist. Only B3's four REVIEW findings are mirrored (L17–L20). The brief tells the builder to read both at Step 0 and mirror them (L22); an addendum from you before launch would be firmer.
2. **Anchors are at `888e25c`.** They will drift in `bible.py`, `lock_gate.py`, `handlers.py` and `tiers.py` once B3's fix lands. The fix2 review's `mocks.py:131/:134` are really lines at B2's fix1 commit `c93e464`; the brief's drift table maps them.
3. **Two B3 test rows must flip.** `test_story_v3_bible.py:197` pins that `prompt_ref` is absent, and `test_b3_end_to_end.py` composes the full handler set and pins `plan_episode(1)` QUEUED. Both are listed rows with a default handling.
4. **Defaults I chose that the design note may overrule:**
   - The join keys a round on a shared `causation_id`, because plan rounds are per episode. It adds a two-field round carrier to `PlanEpisodeStepInput`.
   - Continuity state is derived, not model-written.
   - A translation-only failure is repaired on the same architect result.
   - The role is grant-all-then-revoke on the seven forbidden tables, created by fixtures only.
5. **Pending rulings left for the report:** the production planning role (B4 owns no migration), what "checks EN" does with a mismatch, and the episode critic's model role (Opus by default).

Moot pair `propose.py:309` and `:218` is in "Not in B4" (card #517).

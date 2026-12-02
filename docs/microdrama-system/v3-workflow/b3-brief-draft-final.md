B3 BRIEF: DONE
Both files are written and not committed: `v3-workflow/b3-build-brief.md` and `v3-workflow/chains/b3.toml`. The TOML parses and passes the field check in `b3-pipeline.sh`; anchors were line-checked against B2's head `c93e464`.
- **P0:** `B3-design-note.md`, written with the diff, no critique step.
- **P1:** step-input prompt pins, the three prompts (bible, bible critic, promoted profile), the Joey digest, mock outputs. No B-T4 clause.
- **P2:** `LOCKED → BIBLE`, the `story_v3.bible` handler, completion plus the `plan_episode(1)` continuation through the D5 seam, the crash case, the replacement retry.
- **P3:** deterministic and LLM bible critic, repair loop. **B-T4 bible half:** Joey order; `[TBD]` in a render-required field → CRITICAL → repair → `BLOCKED (failed)` after 1 + 2.
- **P4:** `tiers.py`. **B-T4 tier half:** ≥2 episodes, any line, ≥2 recognisable scenes, off-screen speaker, extras-role speaker.
- **P5:** `story_v3.promote_profile` handler (1 + 1 attempts), completion through the seam.
- **P6:** B-T4 end to end through the composed worker, staging path, V1-unchanged sweep.

Lessons L1–L11 each name a test: the eight you listed, plus B2's three open card items.

**For ruling before any live run:** master §12.1/§18 say the Joey method is "never embedded", while phase-B §4.1 gives the digest to the bible call. The brief defaults to a constant inside the registered prompt and asks the builder to record the reading.

**Two things B3 must change in B2's code:**
- The LOCK Approve's bible enqueue carries no prompt pins.
- The story lane's gateway answers every call with a proposal output.

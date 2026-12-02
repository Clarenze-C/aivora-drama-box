# Fix round: dramabox-b5 (exactly one round)

A review of the build at HEAD 92f6b9e107 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/season_critic.py:534 — Closure revalidation skips tier-only, bible-only, and seam-only revisions and checks only episodes after the earliest target in other rounds. An unrelated Revise can therefore erase an unresolved `continuity-dependent` CRITICAL for a prop mismatch, leaving only a MAJOR and allowing Approve before the dependent pack is repaired.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/finalization.py:391 — Demand key recovery reads the first stored bible output. If a later accepted attempt introduces a seed prop that a pack references as `@1`, the key is missing and finalization fails before STORY LOCK opens.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/finalization.py:553 — The binding uses stored continuity from before the Revise for surviving packs. If episode 1 changes a prop holder and episode 2 never touches that prop, episode 2 can survive with the old holder in its stored state. A later episode 3 Revise then starts from the wrong holder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/season_rules.py:363 — Wardrobe effects remain valid for the rest of the episode. After authorized same-day changes from A to B and B to C, a third change back to B passes without an effect because the critic reuses the first authorization.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:278 — B-T8 requires exact scene usage for each prop and state. Derivation drops `state_key` and the prop-to-holder association, so a sealed prop and an opened prop collapse into one demand with no way to recover which scene uses each state or holder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/bible_revision.py:248 — A section-only Revise silently discards changes the model returns in the untargeted seam. The attempt succeeds even though L15 requires refusing output fields the handler would drop.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:435 — OR-1 requires the live lock approval from the same transaction. The query also accepts a committed approval, so a caller can pair its historical IDs with the current revision and enqueue at `current + 1` without a decision to advance the fence.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/story_lock_view.py:738 — Tab 3 uses a recomputed binding where it needs the persisted document. During a Revise it labels regenerated packs `current` even while the persisted binding still names their earlier versions. It also misses the missing-document blocker that Approve enforces.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-build-brief.md still governs: same file scope, same stated rules, same
  acceptance tests.
- One test per finding: a test that fails before your change and passes after it. Extend
  the suite the build already used; do not rewrite it.
- Tests: while fixing, run only the new tests and the tests of the files you change. Run the
  build's full suite ONCE, at the end; if something fails, re-run the failing tests, not the
  suite. The chain runs the full suite again after you finish.
- No refactors, no drive-by fixes, no new findings from you — those are cards for another
  day, and spending this round on them is how builds stall.
- Commit your work when done (the chain also WIP-commits anything you leave uncommitted,
  in scope, before the check).

Final message (your `--out` file): one line per finding above, each saying what you changed
to resolve it, in the same order. Nothing else.

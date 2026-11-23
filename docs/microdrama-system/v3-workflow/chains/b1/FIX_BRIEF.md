# Fix round: dramabox-b1 (exactly one round)

A review of the build at HEAD 098fcb38b5 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3.py:94 — D2 targets LOCK (`SEASON_CONCEPT`, phase-B §3.3), but this validator requires the proposal target on `STORY_LOCK` and rejects it on `SEASON_CONCEPT`; valid LOCK approvals fail and existing STORY LOCK commands break.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/reader.py:52 — The V3 reader discards the episode’s season ID and never compares it with the binding’s season; a binding containing another season’s approval and pack returns that season’s story when episode numbers match, violating B1R2-2.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/reader.py:111 — Approval validation never checks `gate_type` or `action`; a binding referencing a `SEASON_CONCEPT` or `REJECT` event is accepted as STORY LOCK approval authority.
- [BLOCKING][prod] microdrama/src/microdrama/references/v2_planning.py:388 — Ancestry validation checks only `record.season_id`, skipping episode-bound records such as `PromptManifest`, `SceneWardrobeAssignment` and `StateEvent`; naming an unrelated V1 season permits legacy writes for a V3 episode.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_story.py:732 — `findings` requires at least one item, so a clean episode or season critic report cannot be sealed or persisted without fabricating a finding.
- [BLOCKING][prod] microdrama/src/microdrama/editing/variants_service.py:1658 — `generate_hook_candidates` calls `_export_hooks` directly without passing through guarded `EditingService._execute`; a V3 episode lacking legacy documents raises `NotFound` instead of B-T2’s required `WORKFLOW_MISMATCH`.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b1-build-brief.md still governs: same file scope, same stated rules, same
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

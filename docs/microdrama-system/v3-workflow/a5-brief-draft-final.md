A5 BRIEF: DONE

Two files written, nothing launched, nothing committed:
- `docs/microdrama-system/v3-workflow/a5-build-brief.md` — in `a4-build-brief.md`'s shape; worktree `.scratch/a5-ui` / `feat/a5-ui` off the recorded A4 head; zero-migration plan (else 0037; tail audited, head is `0036_v3_amendments.sql`); A4's safety rules with `/tmp/claude-0/a5-basetemp`; report top marker `A5: ALL PACKAGES DONE`; A1–A4 gaps are findings, not patches.
- `docs/microdrama-system/v3-workflow/chains/a5.toml` — diff vs `a4.toml` is exactly the named deltas (name, cwd, brief, out_dir, `safety_path=false`, `size="L"`, xhigh efforts, `review_not_before=2026-11-20T10:40:00Z`, `verify_timeout_s=7200`, a5 marker + `a5-chain-verify-*` basetemps); `tomllib` parses OK.

Packages (P0 note + 7 code packages, one commit each) with A-T7 mapping:
- **P0** `A5-design-note.md` — with the diff; TabVector contract, precedence, the named finite combination matrix, route/template inventories, poll design, V1-unchanged, lock audit.
- **P1** TabVector read model + contracts (`review/v3_progress.py`) → typed vector, every combination, precedence, open vs unopened gates, unavailable phases.
- **P2** Extended `progress.json` + vanilla-JS poll (single-flight, 5 s, visibility-gated, visible recovery banner) → polling without overlap + visible recovery; R-11.5.
- **P3** Home + Episodes board + selected episode + header/tabs/badge, one primary action (N18) → selected episode, one primary action per tab; R-11.2/11.3/11.4.
- **P4** Recovery + quota/provider waits screens (A3's recovery service, `track_waits`) → visible recovery from failures.
- **P5** Costs screen over A2's Costs API (separate quantities, panels, season total vs budget) → real routes/templates gate; R-11.5.
- **P6** Amendment impact + Confirm screens over A4's JSON routes (cost first; stale impact = visible refusal; `NOT_AVAILABLE` explained) → §12.6.
- **P7** `test_a5_at7.py` — the full A-T7 matrix end-to-end through real routes and templates + V1-unchanged sweep.

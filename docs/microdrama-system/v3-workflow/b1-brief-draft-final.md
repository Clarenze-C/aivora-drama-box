**B1 BRIEF: DONE**

Two files written, nothing committed, nothing launched:
- `docs/microdrama-system/v3-workflow/b1-build-brief.md` (a6c shape; Step 0 = anchor re-verify + tail re-audit + report skeleton; "Not in B1" lists readiness (1), (3)–(6), (9) as B2–B5/B4/B7 work)
- `docs/microdrama-system/v3-workflow/chains/b1.toml` — `python3 -c tomllib.load` parses OK; name/cwd/out_dir/safety_path/size per spec, no `review_not_before`, basetemps `b1-chain-verify-*`, verify order marker → lint → contracts-check → unit → pipeline → v3-pilot → pilot → v3+contract last.

Packages (one commit each) with the B-T mapping:

| Pkg | Builds | Gate |
|-----|--------|------|
| P1 | Migrations B-1..B-4 (0080–0083) + catalog + L27 tracer rows + populated V1+V2 upgrade + direct-SQL DDL cases | **B-T1** (migration), **B-T2** (DDL) |
| P2 | `S/contracts/v3_story.py` + `V3ProductionLimits` (≥9000 refused) + contract bump + no-drift oracle (`git diff --exit-code 9757d42`) | **B-T1** (drift), **B-T2** (validators/classification) |
| P3 | `StoryV3Store` (no advisory lock, no doc FOR UPDATE) + generation-round store | prepares B-T3 |
| P4 | Prompt registry mechanics (`resolve_prompt`, calculated hash) | prepares B-T6 |
| P5 | Compatibility reader (season + extension bindings, no fallback) | **B-T2** (reader) |
| P6 | Module guards per note §4 + `guard_inventory.py` shared fixture | **B-T2** (guards) |
| P7 | D2 delta (`RevisionTargetKind`, `V3DecisionCommand.target`) + regenerated `schemas/v3` | registers D2 |
| P8 | Five `story_v3.*` registrations + claim-boundary skip (B1-11) | **B-T2** (claim) |
| P9 | B-T1/B-T2 end-to-end sweep + V1-unchanged re-proof + clause mapping | **B-T1 + B-T2** complete |

Verified while drafting: base `feat/v3-m0m4` @ `6ab70b9` has tail `0070` (0080 free); readiness (2)'s "three new tables" = documents/bindings/generation-rounds (L27), with `v3_llm_prompts` unguarded per LOCK-ORDER v1.4.1 §3; a6c's `verify_timeout_s = 7200` kept (pilots add minutes, not hours).

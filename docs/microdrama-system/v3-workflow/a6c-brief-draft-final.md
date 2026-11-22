A6c BRIEF: DONE

Written: `docs/microdrama-system/v3-workflow/a6c-build-brief.md` (a6b-brief shape; "with the diff" — builder writes `A6c-design-note.md` as P0, no critique step; migrations 0060–0069 only; v3-cards sibling rules, LOCK-ORDER v1.4 proposals not edits) and `docs/microdrama-system/v3-workflow/chains/a6c.toml` (dramabox-a6c, `.scratch/a6c-prod`, size L, safety_path, no `review_not_before`; TOML parse-checked). Verify order: marker `head -12 … | grep 'A6c: ALL PACKAGES DONE'` → `make lint` → `tests/unit` → `tests/integration/pipeline` → `make v3-pilot` (offline env) → last `tests/integration/v3 tests/contract`; basetemps `a6c-chain-verify-*`.

Packages and the acceptance mapping:

- **P0** `A6c-design-note.md` (main checkout, before code, kept current; not committed by builder)
- **P1** migration `0060_v3_provider_qualifications.sql` + catalog rows → **A-T16** (populated-V1 upgrade, guards, checksums unchanged)
- **P2** qualification gate: reader + startup/dispatch enforcement, composed with capability/rights/preset + A0's gate → **A-T15** "expired qualification refused"
- **P3** `build_production_world` + serve/worker `--composition production`, role deps (DB/head, object store, gateway-if-LlmStep), fail-closed with the list, test seam refused → **A-T15** roles half + staging unchanged
- **P4** scheduler + sender roles: `scheduling/__main__.py` composition selection (offline path byte-identical), A6a's `build_sender` hook wired (shared file with v3-cards — listed) → **A-T15** "scheduler starts without its own health" + roles half
- **P5** serve readiness consumes A6b `health()`; interval into Settings (OQ-2 carry) → completes **A-T15** dependency matrix
- **P6** `make v3-pilot` target + runner: V3 shell end to end with test handlers, offline/mock only, `out/v3-pilot/` report → **A-T17** clause 2
- **P7** end-to-end proofs + V1-unchanged sweep → **A-T15..A-T17** mapping table; A-T17 clause 1 (`make check` + V1 `make pilot`) stays the orchestrator's gate

Base: `d62705e` (`feat/v3-integrate`, confirmed in `.scratch/v3-integrate`); migration tail there is `0036, 0040, 0050`, so 0060 is A6c's number. No code launched, nothing committed.

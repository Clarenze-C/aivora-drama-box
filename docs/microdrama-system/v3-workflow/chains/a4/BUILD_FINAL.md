**A4: ALL PACKAGES DONE** — report at `docs/microdrama-system/v3-workflow/a4-build-REPORT.md`, A4 head `e8ceefd` on `feat/a0d-gateway`.

- **P0** `A4-design-note.md` (main checkout, orchestrator commits) — migration plan, `effective_approval` contract, reader inventory, coordinator, Confirm/apply, LOCK-ORDER v1.4 proposal, test plan; 394 lines.
- **P1** `782c6e7` — migration 0036 (`amendments`, `approval_supersessions`, append-only + guards) proves a drift-free upgrade on a populated 0035 database (A-T16 arm).
- **P2** `8091872` — `effective_approval`/`approval_is_effective` wired into every authority reader (8 inventory rows + grep proof); V1 proven byte-for-byte unchanged (775 unit tests + per-reader proofs).
- **P3** `a6d4154` — the coordinator: registry, OQ-1 closure, cost estimate, `impact_sha256`, plan (6 tests; determinism, rewind-rule mirroring, prior-amendment sensitivity).
- **P4** `222c0fc` — Confirm + the one apply transaction in §7.3 order, stale-impact refusal, queued-publication invalidation, rollback-on-failure after step 2, `amendment.applied`, routes.
- **P5** `fbc7bd1` — A-T12b complete: published-immutability matrix (3 arms), foreign-owner/service-credential/dead-session/CSRF revalidation, and the four races (admission, concurrent decision, two Confirms, rewind) — park-barriered, 15 s `lock_timeout`, tracer enforcing, 3 stable runs.
- **sweep round** `e8ceefd` — the full contract sweep's two findings fixed: the posts invalidation write moved to `publishing/service.py` (core boundary), and the payload-count literal bumped 58 → 62.

Final counts: `tests/contract` **478 passed**; `tests/integration/v3` **333 passed** + 1 load-flake (`test_runtime_lanes` two-process timing — passes alone and with its file 15/15, unrelated to the A4 diff, recorded); unit sweep 775 passed; `make lint` clean. Zero tracer registry entries. `make check`/`make pilot` left to the orchestrator's gate.

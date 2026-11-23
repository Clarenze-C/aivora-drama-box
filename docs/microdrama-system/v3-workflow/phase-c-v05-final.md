**18 findings applied, 0 skipped** (OC-1…OC-12, OC-C1…OC-C4, OC-O1, OC-O2), plus the 2 accepted cross-phase fold-ins (OF-3 carrier exclusions, OG-3/GD5 provisional-price exception) — 20 applied in total.

Report: `docs/microdrama-system/v3-workflow/phase-c-v05-REPORT.md`

Summary of the job:

- **`phase-C-spec.md` v0.4.1 → v0.5** (the only file changed): all five BLOCKING seams fixed with the review's exact text — the `cast_v3.enter_casting` entry job with two triggers and CD7, the step-4 proposal's two branches (`approve_setup_budget` / `amend_account_cap`), the two live budget blockers (`forecast_gate_blockers` + `cast_step04_blockers`), the `cast_v3.open_cast_lock` supersede/reopen mechanism, and the new §10.1 lock order audited against LOCK-ORDER v1.3. C-T13 split into C-T13a–f per OC-11.
- **Operator rulings (19 Nov)** applied as chosen: OC-O1 (B) — O-11 stored verbatim with no territory text, `territories = TH` separate; OC-C2 (A) — Drama-local recovery admission, ARISA keeps flock (PC5-2 superseded); OC-C4 (A) — one-time CSV snapshot load, CD6 + `botnoi_refresh` deferred; OC-C1/OC-C3 kept as-is (C9b and the adoption helper stay in C).
- **Fold-ins**: OF-3's `release_carrier IS NULL` exclusion at every C episode enumeration (§8 step 5); GD5 registered as CD10 (pilot initial-batch-only provisional quote, built in C3, re-roll/generate-next refuse typed).
- **Deferrals**: §13 gained "Deferred after the pilot" (ARISA-side protocol card; live Botnoi refresh card). **SPEC-v3.md untouched** — no Phase-C ruling names a SPEC-v3 edit.
- Cross-phase requests (B ×2, A4, LOCK-ORDER ruling, V1-LOCKFIX build order, master errata, two Mission Control cards) are listed in the report for the orchestrator; nothing committed.

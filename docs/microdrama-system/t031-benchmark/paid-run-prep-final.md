T031 PREP: NEEDS RULING

- **Experiment id:** `24ff8cbc-02a4-4562-838e-772c3890614a`
- **Run sheet:** `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/PAID-RUN-SHEET.md`

**Done (offline, no paid calls, nothing signed):** step 2 DB UP (`127.0.0.1:44833`); step 3 `register` created (episode `b1e8e37b…`, 8 assets, 10 bindings, preset; prior canary spend 70,927 µUSD reported, not moved — the canary's rows did *not* block anything); step 5 authored `plan.json`/`seal.json` (+ preliminary draft auth) into `/root/.secrets/drama-box/t031-run/` (0700), all sha256 recorded in the sheet; `quote`/`verify` flag-and-shape dry-checks confirmed by source read only.

**Blocker (steps 6–7):** the kept canary cluster's `schema_migrations` stops at **0025** — the ten `benchmark_*` tables don't exist, so `benchmark prepare` refuses (`relation "benchmark_experiments" does not exist`). `canary_db.py up` can't fix it (it early-returns "already up" without migrating, `tools/canary_db.py:250-255`). The direct `migrate()` call — the identical path `up`'s seeder uses — was **held by the Blast Radius hook** ("would have: run migrations"), so per the hook and the hard rules I stopped rather than retry or route around it. The migration is purely additive (verified by reading the SQL; triggers scope only to the new tables; canary rows untouched). The run sheet's NEEDS RULING section carries the exact held command; after a ruling it's just that command, then re-run steps 6–7 verbatim from the sheet.

The sheet also has exact copy-pasteable commands for steps 8–19 (env preamble sourcing the DSN from `out/canary-db.json`, the full `quote --fields` JSON template with units and the ÷3600/gpu-type gotchas, `decision.json` and billing-evidence formats, per-step actor labels).

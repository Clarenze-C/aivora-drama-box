B6 DATE BOMB: FIXED

- Base `ca296e3` → head `f61ed42`, branch `feat/b6-tabs` (worktree `.scratch/b6-tabs`); one commit, tests-only.
- Change: `_seed_rights_row` gained `recorded_at: datetime | None = None` — when given it writes the row's
  `created_at`; when absent the insert is identical to before. `created_at` is a plain insertable column
  (`timestamptz NOT NULL DEFAULT now()`, `migrations/0006_registries.sql:49`; not in the immutability trigger's
  column list, and the trigger is UPDATE-only anyway).
- The expired case (version=3) now passes `recorded_at=T0` (2026-11-01): recorded before
  `expires_at=2026-12-01`, validated at 2027-01-01 — deterministic on any run day. No assertion, `match=`,
  production code, xfail or skip touched.
- Red before (reproduced on the base): the single test failed `SchemaInvalid: current rights registry row
  failed validation` (`src/microdrama/references/v2_dispatch_context.py:121`).
- Green after: single test `1 passed in 7.31s`; whole file `11 passed in 352.54s`; ruff check + format clean
  (both runs under `systemd-run -p CPUQuota=45%`, basetemp `/tmp/claude-0/b6-datebomb-basetemp`).
- Sweep: the two prescribed greps (`datetime(2026, 12`, `datetime(2027`) over `tests/` hit only the fixed
  case (`test_t047_v2_composed_acceptance.py:1243`, `:1250` — the latter is the unchanged `at=` validation).
- Broader near-wall-clock scan (fixed 2026-08→12 dates elsewhere in `tests/`): all live behind injected
  clocks or explicit `now=` arguments (`FakeClock` in provenance/budget/references/constraints, `fire(now=)`
  in scheduling) — no other fixed-date-vs-DB-stamped-row comparison found; nothing else to fix, nothing changed.

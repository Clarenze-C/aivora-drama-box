Done — **B6 DATE BOMB: FIXED**.

- **Base → head:** `ca296e3` → `f61ed42` on `feat/b6-tabs` (one commit, tests-only).
- **Change:** `_seed_rights_row` gained `recorded_at: datetime | None = None`; when given it writes the row's `created_at`, when absent the insert is exactly what it was. `created_at` is a plain insertable column (`migrations/0006_registries.sql:49`), so the documented route worked. The expired case now seeds with `recorded_at=T0`, giving record 1 Nov → expires 1 Dec → validated 1 Jan, deterministic forever. No assertions, no `match=`, no production code, no xfail/skip.
- **Red → green:** reproduced the `SchemaInvalid` at `v2_dispatch_context.py:121` on the base first; after the fix the single test passes (7.31 s) and the whole file passes 11/11 (5:52), both under `systemd-run -p CPUQuota=45%` with the prescribed basetemp. ruff check + format clean.
- **Sweep:** the two prescribed greps hit only the fixed case (the `at=datetime(2027, 1, 1)` validation left unchanged). Broader scan of other near-wall-clock fixed dates in `tests/` found only FakeClock- or explicit-`now=`-driven cases — nothing else compares a fixed date against a DB-stamped row.
- **Report:** `docs/microdrama-system/v3-workflow/b6-datebomb-REPORT.md` in the main checkout, uncommitted as instructed. No push; verify2 can run the full suite when ready.

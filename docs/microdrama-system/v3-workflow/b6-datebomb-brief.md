# B6 verify2: one test that started failing on 1 Dec 2026 because it hardcodes that date (Small fix)

Orchestrator: Opus, 1 Dec 2026 ~16:10Z.

- **Worktree:** `/root/AIVORA/drama-box/.scratch/b6-tabs`, branch `feat/b6-tabs`. Record `git rev-parse HEAD` as the base.

## The red

The B6 chain's verify2 failed on `tests/integration/validation` (log:
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b6/VERIFY-fix.log`, around line 120–220):

```
FAILED tests/integration/validation/test_t047_v2_composed_acceptance.py::test_registry_resolver_and_context_gate_rights_and_references
E  microdrama.contracts.errors.SchemaInvalid: current rights registry row failed validation   (v2_dispatch_context.py:121)
```

**The cause is a date bomb in the test, not B6's code.** B6 changed neither this file nor the rights code.
- `test_t047_v2_composed_acceptance.py:1239` seeds an ELIGIBLE row with `expires_at = datetime(2026, 12, 1, tzinfo=UTC)`.
- `_seed_rights_row` (`:1181`) does not set `created_at`, so the database stamps the real wall-clock time.
- `contracts/registries.py:62` refuses an ELIGIBLE record whose `expires_at <= recorded_at`, and `recorded_at` is the
  row's `created_at`.
- The test's own comment says the row must expire after its recording date. That held until the wall clock passed
  1 Dec 2026 00:00Z; from then on, the seeded row is invalid.

## Do

1. **Reproduce first:**
   `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b6-datebomb-basetemp tests/integration/validation/test_t047_v2_composed_acceptance.py::test_registry_resolver_and_context_gate_rights_and_references`
   from `microdrama/`. It should be red.
2. **Fix the fixture so it no longer depends on the wall clock:**
   - Give `_seed_rights_row` an optional `recorded_at: datetime | None = None`. When given, write it to the row's
     `created_at`; when absent, insert exactly what is inserted today.
   - In the expired case, pass `recorded_at=T0` (`:105`, 1 Nov 2026), so the row is recorded before `passed` and is
     validated after it (`at=datetime(2027, 1, 1)`, unchanged).
   - Check that `created_at` is a plain insertable column (the 0001/0002 DDL). If it isn't, use whatever deterministic
     route keeps the same three dates, and say which in the report.
3. **Constraints:**
   - Do not change any assertion or `match=`, `contracts/registries.py`, or any production code.
   - Do not mark anything xfail or skip.
   - `grep -rn 'datetime(2026, 12' tests/` and `grep -rn 'datetime(2027' tests/`. Fix the same way any other case that
     compares a fixed date with a row the database stamps with the wall clock. List the rest unchanged in the report.
4. **One commit:** `fix(microdrama): t047 rights fixture - record the expired row at T0, not the wall clock (date bomb)`.

## Tests

Run only that test, then the whole file `tests/integration/validation/test_t047_v2_composed_acceptance.py`. Run under
`systemd-run -p CPUQuota=45%`, with basetemp `/tmp/claude-0/b6-datebomb-basetemp`. Do NOT run the full suite or
`make check`; the chain's verify2 runs it after you.

## Safety

Offline/mock only. No `rm`, no stash, no push. Never print env or secrets. Change only files under
`microdrama/tests/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b6-datebomb-REPORT.md` (main checkout, not
committed).
- **First line:** `B6 DATE BOMB: FIXED`, or `B6 DATE BOMB: NEEDS RULING` and why.
- Then, under 15 lines: the base and head SHAs, the change, red before and green after, and any other date-dependent
  cases found.

# K4 LOCKFIX: DONE

(base `0edddf0` → HEAD `aeea612`, branch `feat/v3-integrate2`)

## Base and HEAD

- Base: `0edddf08e0d12c95e101565cb6c69419cc567a50` (branch `feat/v3-integrate2`, clean tree at start)
- HEAD: `aeea612` — `fix(microdrama): K4 - id-ordered FOR UPDATE prelocks for the V1 reference_versions writers` (test + fix, one commit, paths staged by name; never amended)

## What changed

Lock order only; no behaviour, data or API change. Both V1 `reference_versions`
writers now take ONE prelock over the full set of `reference_versions` rows the
transaction will lock — `FOR UPDATE` (strongest mode), in `id` order, before any
other `reference_versions` lock — exactly as `LOCK-ORDER-v1.4-draft.md` §5 K4 and
the v1.4 critique rulings (bullet 1, BLOCKING; bullet 2's LO-5 shape) direct.

1. `microdrama/src/microdrama/references/identity_lock.py` `create_lock`: the
   prelock (`SELECT id ... WHERE season_id = %s AND id = ANY(%s) ORDER BY id FOR
   UPDATE`) lands right after the members read, before the version computation,
   before the `identity_locks` insert, and therefore before every
   `identity_lock_assets` insert (whose FK takes KEY SHARE on the parent — the
   insert-then-update LO-5 shape) and before any member update.
   `identity_lock.py:164-175` at HEAD.
2. `microdrama/src/microdrama/references/service.py` `_execute_change`: the same
   prelock over `dependents + current` lands after the `live_version` /
   `dependents_of` reads and before the first supersede update.
   `service.py:1528-1540` at HEAD.

Both transactions know their full set up front (members read; current +
dependents read), so no NEEDS RULING case arose. Results, errors and events are
unchanged: the prelock discards its rows; every subsequent statement is
re-entrant on the held rows; a concurrent commit still surfaces through the same
`update_with_revision` revision guard (typed `StaleRevision`), as before.

Test addition (the red→green race): `microdrama/tests/unit/references/
test_lock_order_races.py` — `test_k4_create_lock_races_explicit_change_without_deadlock`
(+ the `_SupersedeParkTx` helper). No other test edits.

## Red → green evidence

The race parks the explicit change's supersede transaction right after its FIRST
dependent supersede (it holds the WARDROBE row — derived from FACE:fon via a
seeded `asset_lineage` link), then runs the episode-one Gate 2 approval until it
has locked the FACE member (members order `(ref_kind, ref_key, version)` puts
`FACE:face.fon` first) and queues on that WARDROBE; releasing the park closes the
cycle (approval holds FACE, wants WARDROBE; change holds WARDROBE, wants FACE).

- RED (base `0edddf0`, test-only tree):
  `1 failed` — `AssertionError: ('approval', ServiceUnavailable('deadlock detected'))`
  at `racers.assert_no_deadlock()` (SQLSTATE 40P01, translated; the K1 file's
  `_is_deadlock_or_timeout` classifies it).
- GREEN (fix applied): `1 passed in 8.07s`
  (`tests/unit/references/test_lock_order_races.py::test_k4_create_lock_races_explicit_change_without_deadlock`).
  Green outcome: the prelocks serialize the writers; the change commits
  (FACE v1 SUPERSEDED, v2 regenerated), the approval fails the typed revision
  guard (`StaleRevision`) and rolls back whole — no deadlock on either side.

## Tests run

| Lane | Result |
|---|---|
| new K4 race test, RED at base | 1 failed (deadlock — the red signature) |
| new K4 race test, GREEN at HEAD | 1 passed |
| `tests/unit/references` + `tests/contract/references` | 81 passed |
| `tests/unit/editing tests/unit/qa tests/unit/rendering` | 815 passed (33:06; first attempt hit the 10-min background cap and was rerun — no test failure) |
| `tests/integration/pipeline/test_repair_media_chain.py`, `tests/integration/validation/test_t047_v2_composed_acceptance.py`, `tests/integration/v3/test_amendments_readers.py tests/integration/v3/test_discriminator.py` | 67 passed (8:23) |
| `make lint` | clean (ruff check + format --check, 712 files) |
| `tests/unit` (full) | 3353 passed (57:01) |
| `tests/integration/v3` + `tests/contract` (full) | 1056 passed (18:46) |

## Acceptance tests

- **AT-1** PASS — the race test fails at the base (deadlock 40P01) and passes at HEAD (evidence above).
- **AT-2** PASS — both prelocks are id-ordered `FOR UPDATE` before any other
  `reference_versions` lock (`identity_lock.py:164-175`, `service.py:1528-1540`);
  `create_lock` takes its prelock before any `identity_lock_assets` insert (the
  insert sits in the member loop at `identity_lock.py:224+`, after the prelock).
- **AT-3** PASS — every existing identity-lock and reference test passes
  unchanged: targeted lanes 81 + 815 + 67, full `tests/unit` 3353, full
  `tests/integration/v3` + `tests/contract` 1056. The only test-file change is
  the appended K4 section (one helper class + one test); no existing test was
  edited.
- **AT-4** PASS — `make lint` clean; `tests/unit` and v3+contract green; nothing
  red anywhere (no AT-8 waiver needed).

## NEEDS RULING

none

## Resume here

Complete. The fix + test are committed as `aeea612` on `feat/v3-integrate2`;
all lanes green (lint, unit 3353, v3+contract 1056). Nothing outstanding for
the runner beyond its own verify step.

**K4 LOCKFIX: DONE** — report at `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/k4-lockfix-REPORT.md`.

**The change** (base `0edddf0` → HEAD `aeea612`, one commit, paths staged by name):
- `identity_lock.py:164-175` — `create_lock` prelocks every member `reference_versions` row `FOR UPDATE`, `ORDER BY id`, right after the members read: before the `identity_locks` insert, before every `identity_lock_assets` insert (removing the LO-5 FK-upgrade shape), before any member update.
- `service.py:1528-1540` — `_execute_change` takes the same prelock over `dependents + current` before the first supersede update.
- Both transactions know their full row set up front (members read; current + dependents read) — no NEEDS RULING case. Results, errors and events unchanged; a losing writer still fails the same typed `StaleRevision` revision guard.

**Red → green**: `test_k4_create_lock_races_explicit_change_without_deadlock` (appended to `test_lock_order_races.py` with the `_SupersedeParkTx` park helper) steers the exact cycle — the change parked holding the WARDROBE (derived from FACE:fon via a seeded `asset_lineage` link), the approval holding FACE:fon and queued on it. At base: `AssertionError: ('approval', ServiceUnavailable('deadlock detected'))` (40P01). At HEAD: 1 passed — the prelocks serialize the writers, the change commits (FACE v1 SUPERSEDED, v2 regenerated), the approval rolls back on the typed guard.

**Tests** (offline env, CPUQuota, per-lane basetemp):
| lane | result |
|---|---|
| new test — red at base / green at HEAD | 1 failed (deadlock) → 1 passed |
| targeted: references unit+contract / editing+qa+rendering / 4 integration files | 81 / 815 / 67 passed |
| `make lint` | clean (712 files) |
| full `tests/unit` | 3353 passed (57:01) |
| `tests/integration/v3` + `tests/contract` | 1056 passed (18:46) |

**AT-1…AT-4 all PASS** (no waiver needed). One operational note: the first editing/qa/rendering run was killed by the 10-minute background cap and rerun with the 2-hour limit — no test failure involved. The tracer needed no registry change: `reference_versions` is unranked, and the prelocks follow the two-parameter block-statement house shape, so enforce mode stayed green across the whole suite.

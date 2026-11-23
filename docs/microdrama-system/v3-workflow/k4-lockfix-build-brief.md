# Build brief: K4 lockfix (V1 `reference_versions` lock inversion)

Written by the Opus orchestrator on 22 Nov 2026. Runner: ai-chain `dramabox-k4-lockfix`. Builder: GLM-5.3. Size M.
Model it on `v1-lockfix-brief.md` (the K1–K3 fix of 17 Nov): **lock order only**, with no other behaviour, data or API change.

## Why now

Phase C's C9 (CAST LOCK) reuses the V1 identity lock. Fixing K4 before C starts keeps the deadlock out of C9, the riskiest
package.

## The defect

Normative sources: `LOCK-ORDER-v1.4-draft.md` §5 **K4** and §2 rank 4, plus `lock-order-v14-critique-rulings.md`, bullets 1–2.

- `references/identity_lock.py` `create_lock` freezes members in `(ref_kind, ref_key, version)` order, FACE before derived
  WARDROBE (about `:152-157`, `:222-229`).
- `references/service.py` `_execute_change` locks dependents, then current (about `:1527-1546`). It takes no prelock, and the
  change transaction (about `:1516`) holds no common guard.
- The two orders are opposite, so they can deadlock.
- Also: `create_lock` inserts `identity_lock_assets` rows before it takes the parent `reference_versions` FOR UPDATE (about
  `:210-229`). The FK takes KEY SHARE on the parent first, so FOR UPDATE afterwards is an LO-5 upgrade.

Line numbers come from `d62705e`; re-find them at your base.

## The fix

In both transactions, before any other `reference_versions` lock, take ONE prelock over the full set of `reference_versions`
rows the transaction will lock: `FOR UPDATE`, in `id` order. That is the strongest mode, taken first. Everything after it is
re-entrant on the held rows. In `create_lock`, that prelock also lands before the `identity_lock_assets` inserts. Keep every
result, error and event unchanged. If a transaction can't know its full set up front, stop and write NEEDS RULING. Don't
invent another order.

## Where

- Worktree (cwd) `/root/AIVORA/drama-box/.scratch/v3-integrate2`, branch `feat/v3-integrate2`. Base = HEAD at start; record
  it in the report.
- Commit on top. Never amend. Stage your own paths by name: no `git add -A`, no `git commit -a`.
- Same rules as the `## Rules` section of `v3-integrate-build-brief.md`: the offline test env, `--basetemp` at
  `/tmp/claude-0/k4-lockfix-<lane>-basetemp`, never print env/.env/auth headers, avoid `rm`, no stash.

## Tests

- **Red→green:** a two-connection integration test that interleaves `create_lock` and `_execute_change` on shared members.
  Before the fix it deadlocks or records an order inversion in the lock tracer, if the V1 paths register with it, as
  `v1-lockfix` did. After the fix it is clean. Show it red on the base first.
- While working, run the targeted tests: the new test, plus the existing tests that import `references.identity_lock` or
  `references.service` (grep). After a fix, re-run only the failing tests.
- Once, at the end: `make lint`, `tests/unit`, `tests/integration/v3` + `tests/contract`. The runner's verify does the rest.

## Acceptance tests

- **AT-1** The red→green test fails at the base and passes at HEAD.
- **AT-2** Both transactions take the id-ordered FOR UPDATE prelock before any other `reference_versions` lock, and
  `create_lock` takes it before any `identity_lock_assets` insert. Cite file:line in the report.
- **AT-3** No behaviour change: all existing identity-lock and reference tests pass unchanged; no test edits other than
  additions.
- **AT-4** `make lint` is clean; `tests/unit` and v3+contract are green. If AT-8 is the only red, say so; the operator
  waives it.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/k4-lockfix-REPORT.md` in the main checkout (not committed). The
first line must be exactly `K4 LOCKFIX: DONE` or `K4 LOCKFIX: NEEDS RULING`. Sections:
- base and HEAD SHAs;
- what changed, with file:line;
- the red→green evidence;
- tests run, with counts;
- AT-1…AT-4;
- NEEDS RULING (or "none");
- `## Resume here`, kept current before every commit.

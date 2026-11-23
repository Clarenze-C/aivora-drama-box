# Build brief: V3 integrate (A4 + A5 + A6a + A6b on one branch)

Written by the Opus orchestrator on 20 Nov 2026 (session 4c1e37ef). Runner: ai-chain `dramabox-v3-integrate`.
Builder: GLM-5.3. Size L.

## Goal

Produce one branch, `feat/v3-integrate`, that holds A4's shipped head plus A5, A6a and A6b, merged in that order. All four
packages are already Codex-reviewed and shipped individually. This build adds **no features and changes no behavior**. Its
only work is merging, resolving conflicts, and proving the merged tree is green.

## Inputs (read these first)

| What | Where |
|---|---|
| Worktree (your cwd) | `/root/AIVORA/drama-box/.scratch/v3-integrate`, branch `feat/v3-integrate`, created at A4's shipped head (`a04b62c`) |
| A5 (V3 UI shell) | branch `feat/a5-ui`; report `docs/microdrama-system/v3-workflow/a5-build-REPORT.md`, section **Shared-registry edits** |
| A6a (outbox) | branch `feat/a6a-outbox`; report `a6a-build-REPORT.md`, sections **Shared-registry edits** and **Registry inventory** |
| A6b (scheduler) | branch `feat/a6b-scheduler`; report `a6b-build-REPORT.md`, sections **Shared-registry edits** and **A6a event contract pin (OQ-5)** |
| Each package's review + fixes | `docs/microdrama-system/v3-workflow/chains/{a5,a6a,a6b}/REPORT.md` |

**A5's ruling is pending.** A5 is merged at `28facdf`. Its Codex check left one BLOCKING open:
`review/v3_ui.py:239`, where ordinary FAILED jobs show "no UI action" and so have no retry path. The operator rules on it
later ("ship and card" is the default). **Do not fix it in this build.** Note it in the report under "Known open (operator
ruling)". If the ruling asks for a fix, that fix lands later as its own commit and gets merged on top.
**A6a's ruling is pending too.** A6a is merged at `dd5bd10`. Its one open BLOCKING is `notifications/sender.py:157`: after
AMBIGUOUS → flagged retry → 429, later attempts carry `possible_duplicate=False`. Same handling as A5: don't fix it here, and
list it under "Known open (operator ruling)".

A5, A6a and A6b all branched from `ec6b96c` (A4's pre-review head). A4's fix round then added `ec6b96c..a04b62c`
(`core/v3_amendments.py` and its tests), so expect A4-vs-package conflicts in that area too. Migration numbers are already
disjoint: A4 ends at `0036`; A5 owns `0037–0039`, A6a `0040–0049`, A6b `0050–0059`. **Never renumber a migration.**

## Steps

1. Confirm `git rev-parse HEAD` is `a04b62c…` and the tree is clean. Write `Base SHA:` into the report.
2. `git merge --no-ff feat/a5-ui`. Resolve conflicts **in the merge commit**, using the package's **Shared-registry edits**
   list. When both sides add entries to a registry (job specs, catalog rows, routes, metric names, lock ranks), keep both.
   Then run the step's targeted tests (below) and fix only what the merge broke.
3. The same for `feat/a6a-outbox`, then `feat/a6b-scheduler`.
4. At the end, run the full sweep **once** (below), and write the report.

Targeted tests per merge: `make lint`, `tests/contract`, and the test files the merged package's build report lists in its
final sweep / red-green section. If a conflict is **semantic** (both sides changed the same behavior in incompatible ways,
not just adjacent lines), stop guessing. Keep the merged package's side, add a `NEEDS RULING` entry to the report with
file:line and both versions, and carry on.

## Rules

- History: merges only. No rebase, squash, amend or force, and no push. Don't touch other worktrees or branches. No
  `git stash` (the stash stack is shared), and pin anything by SHA.
- Code changes beyond conflict resolution happen only when a test proves the merge broke something. Each one goes in its own
  commit, named `fix(microdrama): v3-integrate - <what the merge broke>`, and is listed in the report.
- Test env, on every pytest run: `MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`, `-p no:cacheprovider`, and
  `--basetemp=/tmp/claude-0/v3-integrate-<lane>-basetemp`. Run heavy lanes under `systemd-run --wait -p CPUQuota=45%` when
  you can.
- Never print env, `.env` or auth headers. Avoid `rm`, because a mod stalls headless jobs on it: use `git` commands, or leave
  files in place.
- Commit after each merge, so a quota stop never loses a resolved merge. Keep a `## Resume here` section in the report,
  current after every merge.

## Full sweep (once, at the end)

`make lint`; `tests/unit`; `tests/integration/v3` + `tests/contract`; `tests/integration/pipeline`. Re-run a failing test
on its own once before treating it as real. Two known host-caused reds don't count against the merge:
`test_at8_isolation_two_processes_serve_their_own_queues` (load timing, card #423, operator waiver), and an `ffmpeg failed:`
with empty stderr (the CPU watchdog; check `/var/log/aivora-critical-monitor.log` for a kill at that minute). Record either
one if it happens.

## Acceptance tests

- **AT-1** `git log --merges --first-parent --format=%s a04b62c..HEAD` lists exactly three merges, in the order A5, A6a, A6b;
  `git merge-base --is-ancestor <branch> HEAD` holds for all three branches.
- **AT-2** `microdrama/migrations/` has no duplicate number, and `0037–0039`, `0040–0049` and `0050–0059` match the files on the
  three branches. `tests/contract` (migration and catalog contracts) is green.
- **AT-3** `make lint` is clean; full `tests/unit` is green; `tests/integration/v3` + `tests/contract` are green, with AT-8 as
  the only allowed red.
- **AT-4** `tests/integration/pipeline` is green (the chain verifies never ran it for A4–A6b).
- **AT-5** `tests/contract/contracts/test_states_routes_jobs.py::test_job_specs` passes: `JOB_SPECS_BY_TYPE` and `JOB_SPECS` stay
  consistent after the three registries merge.
- **AT-6** A6b's `v3-daily-summary` emission still matches A6a's outbox contract, per the A6b report section "A6a event contract
  pin": that report's tests for the pin pass on the merged tree.

## Report

Write `docs/microdrama-system/v3-workflow/v3-integrate-REPORT.md` **in the main checkout** (`/root/AIVORA/drama-box`; don't
commit it). Its first line is exactly `V3 INTEGRATE: DONE`, or `V3 INTEGRATE: NEEDS RULING` when any NEEDS RULING entry
exists. Then give:
- the base SHA, and per merge: the merge SHA, the conflicted files and how each was resolved, and the targeted test counts;
- a shared-registry reconciliation table (registry → entries from each package → merged result);
- the migration list check; the AT-1…AT-6 results with exact counts; any fix commits; any NEEDS RULING entries; and
  `## Resume here`.

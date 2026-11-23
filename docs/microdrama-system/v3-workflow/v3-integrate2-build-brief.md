# Build brief: V3 integrate 2 (cards + A6c onto the integrated tree)

Written by the Opus orchestrator on 21 Nov 2026. Runner: ai-chain `dramabox-v3-integrate2`. Builder: GLM-5.3.

**Same goal, steps, rules and full sweep as `v3-integrate-build-brief.md`** (read it first). Only these differ:

- Worktree (your cwd): `/root/AIVORA/drama-box/.scratch/v3-integrate2`, branch `feat/v3-integrate2`, created at `d62705e`
  (`feat/v3-integrate`).
- Merge, in this order, each with `git merge --no-ff`: **`feat/v3-cards`** (report `v3-cards-REPORT.md`), then
  **`feat/a6c-prod`** (report `a6c-build-REPORT.md`, section "Shared-registry edits"; design note `A6c-design-note.md`). Both
  branched from `d62705e`. A6c's report lists any edits it made to files `v3-cards` also touched: resolve those so **both**
  the card fix and A6c's change hold.
- If either chain stopped with a BLOCKING still open after its check (its `chains/<name>/REPORT.md` says so), merge it as-is.
  Don't fix it here; list it under "Known open (operator ruling)".
- Migrations: A6c owns `0060–0069`; cards none (or `0070–0079` if its report says so).
- Full sweep adds `make v3-pilot` (offline env) and runs AT-8 alone 20 times in a row (C4's barrier must hold on the merged tree).

## Acceptance tests

- **AT-1** `git log --merges --first-parent --format=%s d62705e..HEAD` lists exactly two merges, cards then A6c; both branches
  are ancestors of HEAD.
- **AT-2** No duplicate migration numbers; A6c's `0060–0069` files are byte-identical to `feat/a6c-prod`'s.
- **AT-3** `make lint` clean; `tests/unit`, `tests/integration/pipeline`, `tests/integration/v3` + `tests/contract` green.
- **AT-4** `make v3-pilot` passes; AT-8 passes 20/20.
- **AT-5** Each card C1..C11's red→green test (named in `v3-cards-REPORT.md`) still passes on the merged tree.

## Report

`docs/microdrama-system/v3-workflow/v3-integrate2-REPORT.md` in the main checkout (not committed). First line exactly
`V3 INTEGRATE2: DONE` (or `V3 INTEGRATE2: NEEDS RULING`). Same sections as `v3-integrate-REPORT.md`.

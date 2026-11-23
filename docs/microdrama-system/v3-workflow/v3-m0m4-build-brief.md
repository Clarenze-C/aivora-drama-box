# Build brief: merge the main branch (T031 R5 + reaper) into the v3 tree

Written by the Opus orchestrator on 23 Nov 2026. Runner: ai-chain `dramabox-v3-m0m4`. Builder: GLM-5.3. Size M.

## Goal

Produce one tree that holds both:
- all of v3 Phase A plus the K4 lockfix (`feat/v3-integrate2`'s head); and
- everything on `feat/microdrama-m0-m4`: mostly T031 R5 run-readiness (`tools/t031_*`, `pipeline/experimental_world.py`,
  `rendering/` staging/boot), the `ProviderOperationResult.sampler_ms` contract regen, and the test-Postgres guard/reaper
  `66211ed`.

The operator ruled (DECISIONS, "Phase B: Opus review rulings", Branch) that this lands on `feat/microdrama-m0-m4` and is
pushed. The orchestrator fast-forwards and pushes after this chain ships; you do neither. This build adds **no features
and changes no behaviour**. Its work is the merge, the conflict resolution and a green tree.

## Inputs

| What | Where |
|---|---|
| Worktree (your cwd) | `/root/AIVORA/drama-box/.scratch/v3-m0m4`, branch `feat/v3-m0m4`, created at `feat/v3-integrate2`'s head after K4. Record it as `Base SHA:` |
| Other side | branch `feat/microdrama-m0-m4` (merge base `0cda424`; 26 commits touch `microdrama/`) |
| T031 context | `docs/microdrama-system/t031-benchmark/` (R5 reports) and `git log 0cda424..feat/microdrama-m0-m4 -- microdrama/` |
| v3 context | `v3-integrate2-REPORT.md`, `a6c-merge-REPORT.md`, `k4-lockfix-REPORT.md` |

## Steps

1. Confirm a clean tree; write `Base SHA:` into the report.
2. `git merge --no-ff feat/microdrama-m0-m4 -m "Merge branch 'feat/microdrama-m0-m4' (T031 R5 + reaper) into feat/v3-m0m4"`.
3. Resolve conflicts **in the merge commit**:
   - **Generated contract files** (`microdrama/contracts/**`, including `examples/v1/manifest.json`): don't hand-merge. Take
     either side, then run `make contracts` (`python -m microdrama.contracts.build --write`), and stage the regenerated files.
     `make contracts-check` must pass.
   - **Registries** (job specs, catalog rows, routes, metrics, settings): when both sides add entries, keep both.
   - **Migrations:** never renumber. If both sides add a migration with the same number, stop and write NEEDS RULING.
   - **Semantic conflicts** (both sides changed one behaviour incompatibly): keep v3's side, add a NEEDS RULING entry with
     file:line and both versions, and carry on.
4. Targeted tests while working: `make contracts-check`, `make lint`, `tests/contract`, the T031 test files
   (`tests/unit/**/test_t031_*`), and the test files for any module that conflicted. After a fix, re-run only the failing
   tests. A fix beyond conflict resolution goes in its own commit, `fix(microdrama): v3-m0m4 - <what the merge broke>`.
5. Once, at the end: `make check` (offline env). The runner's verify does the rest.

## Rules

Same as the `## Rules` section of `v3-integrate-build-brief.md`: merges only, no rebase/amend/force/push/stash, the offline
test env on every pytest run, `--basetemp=/tmp/claude-0/v3-m0m4-<lane>-basetemp`, never print env/.env/auth headers, avoid
`rm`, commit after the merge, keep `## Resume here` current. Touch no other worktree or branch.

## Acceptance tests

- **AT-1** `git log --merges --first-parent --format=%s <base>..HEAD` lists exactly one merge, and `feat/microdrama-m0-m4` and
  `feat/v3-integrate2` are both ancestors of HEAD.
- **AT-2** No duplicate migration numbers. `make contracts-check` passes.
- **AT-3** `make check` passes: its last line reads `make check: all offline checks passed`.
- **AT-4** `make pilot` and `make v3-pilot` pass, and AT-8 passes 20/20 (runner verify).
- **AT-5** Every conflict hunk is listed in the report, with the side it keeps and why.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-m0m4-REPORT.md` in the main checkout (not committed). The first
line must be exactly `V3 M0M4: DONE` or `V3 M0M4: NEEDS RULING`. Sections:
- Base SHA;
- conflicts and resolutions;
- fix commits;
- tests, with counts;
- AT-1…AT-5;
- NEEDS RULING (or "none");
- `## Resume here`.

# A2 build: budget hierarchy, steps, cap amendments, lookup, STORY LOCK attach, Costs API — migrations 0032–0034 (GLM build; drama-box repo)

Orchestrator: Opus, 16 Nov 2026. Base: **A0-D + A1 ACCEPTED** at `307a81e` on `feat/a0d-gateway`.
The A2 design note is **ACCEPTED at v1.5** (`ed10ee7`: R4 closed, lock order moved out). This is a
money path: correctness beats speed.

## The requirement (read fully, in this order)

1. **`LOCK-ORDER.md` v1.1**: the single lock order (ranks 0–7b, rules LO-1..LO-8, guards, leaves,
   waivers W1–W3, known defects K1–K2, tracer spec §7). It is binding for every transaction you write
   or touch.
2. **`A2-design-note.md` v1.5**: the binding design; every § is normative, including §8.2's
   per-transaction rank sequences, §8.3's build additions and §10's tests.
3. `phase-A-spec.md` (§5, §6, §10's A2 row, AR-6), `SPEC-v3.md` §11–§12.3. Also `A1-design-note.md`
   v1.4 §5/§9 (the decision transaction A2 attaches to) and `A3-design-note.md` v1.3 §7 (its fence
   rows; note LOCK-ORDER §6's A3 errata: the 451047/48/49 sites are blocking, not try-locks).

If anything is impossible against the code, stop at a red test and explain in the report. Do not
redesign.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD `307a81e`.
Commit on top; never amend; never stage the `.venv` symlink. **If `a2-build-REPORT.md` exists, resume
from its "Resume here".**

**Resume rule (orchestrator, 19:45Z).** Session 1 hit the z.ai limit after writing about 1.7k
uncommitted lines (0032–0034, `tests/lock_tracer.py`, its unit test, `test_budget_hierarchy.py`,
edits in `budget/`, `core/v3_*`, `contracts/`, `analytics/cost.py`) with **no commit and no
report**. If the tree is dirty and no report exists:
1. Do not discard or rewrite that work. First create `a2-build-REPORT.md` with a "Resume here"
   that lists what exists and what is verified (nothing yet).
2. Then verify and commit **package by package, in order**. P0's bootstrap must still run against
   `307a81e`'s production code: use a WIP commit on a scratch branch, per the red-run rule.
3. Commit after every green package. Update "Resume here" before every commit, so a 429 never again
   leaves only uncommitted work.

## Packages, in order (one or more commits each, tests first)

- **P0, lock-order tracer** (LOCK-ORDER §7, A2 §8.3a). Test-only, never imported by production. It
  covers guard identity (LO-C2), the SQL-function registry (LO-C6; register `md_apply_cap_amendment`
  in P3) and LO-6 own-row exemption. **Bootstrap:** run it over the unit + integration suites at
  `307a81e` *before any other change*. Record every violation in the report, each classified as
  C1–C8 / W1–W3 / K1–K2, or **NEW**. Produce the **W2 benchmark table**: every benchmark-domain
  lock sequence, and for each lock it shares with ranked paths (L15, L18–L20, L24, L25), the ranked
  paths that also take it. Put the known items in the registry. Put each NEW item in it as
  `pending-ruling`, with the evidence, **then continue**; the orchestrator rules at the end. Never mark
  an item as safe on your own.
- **P1, migration 0032** (A2 §2.1).
- **P2, migration 0033** (§2.2).
- **P3, migration 0034** (§2.3, §5), registered with the tracer, plus its function-body check.
- **P4, lookup, the lock-chain helper and admission** (§3), then every §8.2 "Fix" row: ingestion and
  verification plan-first (N2R4-2, including 451047); settle; recovery; `expire_stale`;
  `_verify_invoice` (LO-C3: plan-first, or removal with its test caller; record which and why).
  Also LO-C2's ancestry-constrained child locks in `lock_scope_track`, `_lock_extension` and
  `open_gate`.
- **P5, pre-STORY LOCK protocol + STORY LOCK attach** (§4); activate `create_v3_season` /
  `create_v3_episodes` (AR-6).
- **P6, forecasts + the Costs data API** (§6) and the §7 command-table rows.

Migrations **0032–0034 only**. Never edit an applied migration's bytes.

Before each implementation, record a red line per §10 test. **The build's Codex review will check
A-T9..A-T11 and every §10 race test explicitly**, as well as the tracer being on for the whole suite.

## Test rules and hard limits

- Real PostgreSQL for transaction and race tests: two or more connections, bounded `lock_timeout`,
  and barriers placed exactly as §10 says (start barrier before the mutex, never inside a serialized
  section).
- Offline env vars + `env PATH="/usr/sbin:$PATH"` + `systemd-run --scope -p CPUQuota=45% --quiet` +
  `--basetemp=/tmp/claude-0/a2-build-basetemp`. Each command under 10 minutes. No interactive pytest
  flags. `make lint` before every commit. No full `make check` / `make pilot`: the orchestrator runs
  the gate after the review.
- Red runs go through `git show` or a WIP commit on a scratch branch, **never a stash**.
- Offline only. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens.
- At the z.ai limit or a 429: stop clean, commit green work, update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a2-build-REPORT.md`:
- per-package status and commits;
- red/green lines per §10 test;
- the P0 bootstrap table and the W2 benchmark table;
- the `pending-ruling` list;
- the transaction inventory (mutation → rank sequence → writes);
- deviations;
- "Resume here".

Top marker when done: `A2: ALL PACKAGES DONE`. Final message: one line per package, then the report
path.

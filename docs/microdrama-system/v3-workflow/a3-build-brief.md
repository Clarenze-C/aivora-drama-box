# A3 build (GLM): revision fence, cancellation, stale quarantine, per-queue workers. Migration 0035 only.

Orchestrator: Opus, 18 Nov 2026. Base: **A2 complete and gated** at `7d580fc` on `feat/a0d-gateway`
(A2 build + fix1 + fix1b + V1-LOCKFIX; `make check` and `make pilot` green). The A3 design note is
**APPROVED at v1.3** (Codex R5, `codex-a3-r5.md`). This is a money and safety path: correctness
beats speed.

## The requirement (read fully, in this order)

1. **`LOCK-ORDER.md` v1.3**: ranks 0–7b, rules LO-1..LO-8, guards, leaves, waivers W1–W3, tracer
   §7, rulings §6 and §10.
   - It is binding for every transaction you write or touch, and it **wins over the A3 note's §7
     wherever they differ**.
   - The known defects K1, K1b, K2 and K3 are fixed. Their registry entries are gone, so the
     tracer (enforce mode, the conftest default) raises on any regression.
   - §6 "A3 errata": the 451047 / 451048 / 451049 sites are blocking `pg_advisory_xact_lock`, not
     try-locks. Never rely on try semantics there.
2. **`A3-design-note.md` v1.3**: the binding design. Every section is normative, especially §3.2
   (admission versus observation and settlement), §4.1, §5.1, §6.1, §7 (subject to point 1) and
   §9's tests.
3. Supporting: `phase-A-spec.md` (§4, §6, §10's A3 row, AR-6), `SPEC-v3.md` §11–§12.3,
   `A1-design-note.md` v1.4 §6, `A2-design-note.md` v1.5 §6, and `a2-build-REPORT.md` D-7.

If anything is impossible against the code, stop at a red test and explain it in the report. Do not
redesign.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD `7d580fc`.
- Commit on top; never amend; never stage the `.venv` symlink.
- Stage your own paths by name; never `git add -A` or `git commit -a`.
- **Leave the uncommitted edit to `microdrama/tests/integration/v3/test_budget_hierarchy.py`
  untouched**, if it is still there: it is old parked work.

**Resume:**
- If `a3-build-REPORT.md` exists, resume from its "Resume here".
- Otherwise, write it first, with a "Resume here", before any code.
- Update "Resume here" before every commit, and commit after every green package, so a z.ai 429
  never leaves only uncommitted work.

## Packages, in order (tests first; one or more commits each)

- **P0, migration 0035** (§1, §2):
  - the `jobs` fence-input CHECK;
  - `stale_artifacts` with its guards and the N3-4 CHECK semantics;
  - A-T16's A3 part.

  Also the contract rows: `V3ScopedStepInput`, `track.cancelled` / `track.rewound`, and a green
  drift check.
- **P1, the fence** (§3):
  - the single scope-resolution helper, `fence` and `fence_classify`;
  - every §3.2 call site, split into admission versus observation and settlement;
  - season-scope and episode-scope work (§3.3);
  - quarantine while money accounts normally (§3.4), including the N3-6 collector transaction.
- **P2, cancellation** (§4, §4.1):
  - `JobService.cancel_in`, the cancellation sweep and `ScopeCancelled`;
  - cancelled-operation recovery through the authorised V3 path (A0 `adopt_confirmed_cancels`,
    including the AD-11 completion race, and `settle_cancelled_operations`).
- **P3, commands** (§6, §6.1): activate `cancel_season`, `cancel_episode` and
  `rewind_for_amendment` (AR-6). `rewind_for_amendment` is internal only and refuses every
  non-coordinator caller (OQ-4).
- **P4, the lock audit** (§7 under LOCK-ORDER v1.3):
  - the V3 paid `begin` / rearm order, audited separately with separate tests (N3R3-2);
  - §7's seven competing tests in `tests/integration/v3/test_lock_order.py`.
- **P5, per-queue workers** (§5): `--queues` / `--name`, the name lock (N3-9), the incarnation
  fence (N3R3-3) and A-T8.
- **P6, paid-unit recovery and the render forecast gate:**
  - **A-T18:** recovery of a paid unit after a crash, including real process deaths.
  - **D-7:** the V3 render lane's admission calls A2's `forecast_gate_blockers(tx, season_id)`
    (`budget/reports.py`) at first dispatch. A non-empty result keeps the job from dispatching,
    with the blocker per A2 note §6 ("raise the cap or cut scope"). Evaluate it live at every
    admission and never cache it.
  - Tests: one admission above the effective cap, which is refused, and one below it, which is
    dispatched. Production composition registers no gate handlers; that stays A6's job.
- **V1 unchanged (§8):** prove it per the note. Make no "byte-identical" claim about lock
  sequences. Instead, list each V1 lock-sequence change and why it is rank-conformant.

## Lock order

- Every new or changed transaction goes into the report's **transaction inventory**: mutation →
  rank sequence → writes. Multi-row lock queries take an `ORDER BY`.
- Never add a tracer registry entry on your own.
  - If enforce mode raises on new code, fix the code to the rank order.
  - If the order is genuinely impossible, add an entry marked `pending-ruling` with the evidence,
    and then continue. The orchestrator rules at the end.

## Test rules and hard limits

- Real PostgreSQL for transaction, race and subprocess tests:
  - two or more connections and a bounded `lock_timeout`;
  - retries disabled or observed (the `_bounded_races` fixture);
  - barriers exactly as the note says: the start barrier before the first lock, never inside a
    serialized section.
- Race tests must not run concurrently with other heavy test loads: CPU contention shifts their
  interleavings.
- Before each implementation, record a red line per §9 test. Use `git show` or a WIP commit on a
  scratch branch, **never a stash**.
- **The build's Codex review will check A-T8, A-T12a, A-T16 (A3 part) and A-T18 explicitly.** It
  will also check §3.2's admission versus recovery split at every call site, and that the tracer
  stays enforcing for the whole suite.
- Offline env vars, `env PATH="/usr/sbin:$PATH"`, `systemd-run --scope -p CPUQuota=45% --quiet`,
  and `--basetemp=/tmp/claude-0/a3-build-basetemp`. Each command under 10 minutes. No interactive
  pytest flags. `make lint` before every commit. No full `make check` / `make pilot`: the
  orchestrator runs the gate.
- Offline only. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens.
- At the z.ai limit or a 429: stop clean, commit green work, update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a3-build-REPORT.md`, with:
- per-package status and commits;
- red and green lines per §9 test, with exact node ids;
- the transaction inventory;
- the V1 lock-sequence change list;
- any `pending-ruling` items;
- deviations;
- "Resume here".

Top marker when done: `A3: ALL PACKAGES DONE`. Final message: one line per package, then the report
path.

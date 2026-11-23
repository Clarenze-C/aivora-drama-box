A3: ALL PACKAGES DONE

- **P0** (`65b4120`) — migration 0035: the `jobs` fence-input CHECK, `stale_artifacts` with the N3-4 CHECK semantics, the A-T16 A3 part, and the `V3ScopedStepInput` / `track.cancelled` / `track.rewound` contract rows, drift-free.
- **P1** (`1764e19`) — the revision fence: the single scope-resolution helper, `fence`/`fence_classify`, every §3.2 call site split admission vs observation/settlement, season/episode scopes, quarantine while money accounts normally (N3-6 collector transaction).
- **P2** (`713d777`) — `cancel_in`, the cancellation sweep, `ScopeCancelled`, and cancelled-operation recovery through the authorised V3 path (`adopt_confirmed_cancels` incl. AD-11, `settle_cancelled_operations`).
- **P3** (`df7985d`) — `cancel_season` / `cancel_episode` / `rewind_for_amendment` (AR-6; coordinator-only, OQ-4) with scope separation, sweep-status enumeration and replay identity.
- **P4** (`8f6a493`) — the §7 lock audit: the V3 paid begin/rearm order audited and raced separately (N3R3-2) plus the seven competing-transaction tests in both synchronized orders; tracer enforcing throughout; two test-construction findings recorded (the FK KEY-SHARE pin; the unconstructable settle-then-rearm race).
- **P5** (`b727387`) — per-queue workers: `--queues`/`--name`, the N3-9 session name lock on a dedicated connection, the N3R3-3 incarnation fence (`name#token` lease identities, ownership checks before every claim/guarded write), and the whole A-T8 row with real subprocesses.
- **P6** (`86f6e2e`) — A-T18 paid-unit recovery through real process deaths (`os._exit` ×3 + one parent SIGKILL) with a durable `domain_events` provider journal deciding exactly-one-submit, plus D-7's `forecast_gate_blockers` dispatch gate (live per admission, never cached; production registers none).

Final state at `86f6e2e`: v3 integration 293 passed (all §7 races in the same run), lanes 11/11, A-T18 6/6, lock-order 30/30, fence 38/38, contract 477, touched unit subsets 219 + 555, lint clean. One design-level deviation flagged for the review: `WorkerDeployment.v3_job_types` (default-off; A1 §7's guard vs the v3-only budget records). One untracked leftover safe to delete: `microdrama/tests/integration/v3/test_zz_probe.py` (neutralized stub).

Report: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a3-build-REPORT.md`

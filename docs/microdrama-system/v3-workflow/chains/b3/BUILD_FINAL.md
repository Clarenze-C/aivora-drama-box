B3: all packages done. Six commits sit on `feat/b3-bible` (base `b5f15a4`), the tree is clean, and nothing was pushed, merged, rebased or stashed.

- **P0** — the design note (v0.6, `B3-design-note.md`, not committed), written before any code and kept current through P6.
- **P1** `6c2007c` — the three optional step-input pins (set at B2's LOCK Approve), `prompts_b3.py` with the Joey digest embedded and credited, the mock outputs, and the lane gateway answering per call kind.
- **P2** `aee0779` — `LOCKED → BIBLE` (the only edge touched), the `story_v3.bible` handler, its completion through the shipped `finish_in` with the `plan_episode(1)` continuation queued, the bible replacement retry, the lane registration.
- **P3** `0d93fb8` — the deterministic bible critic, the unconditional LLM critic call, and the repair ladder (1 initial + 2 repairs, a fresh call id per attempt and per call kind).
- **P4** `4c2ad00` — the initial tier table, the three promotion triggers, the promotion plan, the effective view.
- **P5** `1b1ba86` — the `story_v3.promote_profile` handler (2 content attempts), its completion through the seam with no season-row lock, its replacement retry.
- **P6** `888e25c` — B-T4 end to end with no scripting, a blocked bible job completed by `retry_failed`, one end-to-end case per B-T4 clause plus the mapping pin, and the staging app's route set pinned to the B2 head's.

Final test counts on the P6 tree:

| Suite | Passed |
|---|---|
| `tests/unit` | 3,460 |
| `tests/integration/pipeline` | 53 |
| `tests/integration/v3` | 879 |
| `tests/contract` | 506 |
| **The brief's sweep** | **4,898, 0 failed** |
| The five other `tests/integration/*` directories (extra, see below) | 336 |
| **Everything run** | **5,234, 0 failed** |

`make lint` and `make contracts-check` are green (146 / 118 / 190), and the migration tail is still 0080–0083 with none added.

For the orchestrator:

- **Pending ruling:** the Joey digest's rights reading (master §12.1/§18 against phase-B §4.1), under "Pending-ruling items" in the report.
- **P6 went beyond the brief in three ways**, all recorded under "Deviations":
  - It adds a case driving the staging app's own intake and decision routes.
  - It asserts the `BLOCKED (failed)` wait in four earlier cases whose docstrings already claimed it.
  - The route guard pins all 53 staging routes, not only the V3 ones.
- **One note for B4 and B5 briefs:** a failed job shows as blocked only if its enqueue carries a `logical_work_id`.
- **Not run here, per the brief:** `make check`, `make pilot` and `make v3-pilot`; the chain's verify runs them.
- **Sessions:** this was the fourth session; sessions 1 and 3 each stopped on a gateway 529.
- **Memory proposal refused:** `propose_memory` is disabled (`MC_LEARNING_ENABLED=false`), so the lessons are in the report, the design note and the local memory files only.

The report is `docs/microdrama-system/v3-workflow/b3-build-REPORT.md`, with `B3: ALL PACKAGES DONE` on line 3.

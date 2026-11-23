# Build brief: V3 cards: fix the open review findings from A4, A5, A6a and A6b

Written by the Opus orchestrator on 21 Nov 2026 (session 4c1e37ef). Runner: ai-chain `dramabox-v3-cards`. Builder: GLM-5.3.

## Goal

Fix the findings the Codex reviews left as cards, on top of the integrated tree. Every item gets a failing test first (red),
then the smallest fix (green), with **one commit per item**: `fix(microdrama): v3-cards <ID> - <what>`. Items C1 and C2 are
the two BLOCKING findings still open after their checks (the operator's default is ship and card, and this is the card fix).

Worktree (your cwd): `/root/AIVORA/drama-box/.scratch/v3-cards`, branch `feat/v3-cards`, created at `d62705e` (`feat/v3-integrate`:
A4+A5+A6a+A6b merged). Context for each item: the package's chain report `docs/microdrama-system/v3-workflow/chains/<pkg>/REPORT.md`,
its `REVIEW.md`/`CHECK.md`, and its build brief. **Parallel sibling:** A6c builds on the same base in `.scratch/a6c-prod`, so
touch only the files these items need.

## Items

| ID | Card | Where | Must hold after the fix |
|---|---|---|---|
| C1 | #472 (A5, BLOCKING) | `review/v3_ui.py:239` + the recovery pass | An ordinary FAILED job in the recovery view gets the same retry/resolution action the A5 brief requires for recoverable jobs (not "no UI action"); the recovery pass covers it; it can't stay BLOCKED_FAILED with no path. |
| C2 | #475 (A6a, BLOCKING) | `notifications/sender.py:157` | After an AMBIGUOUS send, **every** later attempt for that message carries `possible_duplicate=True` until a definitive outcome. Test: AMBIGUOUS → flagged retry → 429 → retry → delivered; the delivered attempt is flagged. |
| C3 | #466 (A4) | `core/v3_amendments.py:337` | An extension rewind to a season-only release target (e.g. `NOT_SCHEDULED`) is refused with the module's typed refusal, not a `KeyError`. |
| C4 | #467 / #423 (AT-8 root) | `tests/integration/v3/test_runtime_lanes.py:138` | The test waits on an explicit startup barrier (the worker has claimed its job) before asserting. AT-8 passes **20 times in a row** (verify runs that loop). Fix only the test unless the production worker has a real race; if it does, say so in the report. |
| C5 | #473 (A5) | `review/v3_progress.py:595` | Each tab shows progress for its own stage; one finished planning job doesn't show 100% on unopened planning tabs. |
| C6 | #474 (A5) | `contracts/v3.py:410` | The A5 progress contracts are in `ALL_MODELS` and in the generated schemas/examples; the contract drift check covers them (regenerate with the repo's generator, not by hand). |
| C7 | #476a (A6a) | `notifications/messages.py:75` | Rendering validates against the registered payload schema; an empty `gate.waiting` payload is a visible render failure, never `/gates/None` marked DELIVERED. |
| C8 | #476b (A6a) | `contracts/v3.py:511` | `available=False` with partial values (e.g. only `approved_count=9`) fails the unavailable-metric contract. |
| C9 | #476c (A6a) | `notifications/__main__.py:80` | A missing credential file gives the concise, named startup error the A6a brief requires, with no traceback. |
| C10 | #476d (A6a) | `notifications/transport.py:174` | Success requires `ok is True`; `"ok": "false"` with a `message_id` is not DELIVERED. |
| C11 | #476e (A6a, test) | `tests/integration/v3/test_a6a_at13.py:177` | The concurrent-sender test uses two real processes (claim/send), as the A6a brief requires, not threads on one in-memory transport. |

If an item turns out to need a design decision the cards don't settle, stop on that item. Write `NEEDS RULING` in the report
with both options, and carry on with the rest.

## Rules

- Migrations: none expected. If one is unavoidable, use `0070`–`0079` only and say why.
- No behavior change beyond the items. No rebase, squash, amend, force, push or stash. Don't touch other worktrees.
- Test env on every pytest: `MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`, `-p no:cacheprovider`,
  `--basetemp=/tmp/claude-0/v3-cards-<lane>-basetemp`. While working, run only each item's targeted tests. Run the full sweep
  **once**, at the end: lint, `tests/unit`, `tests/integration/pipeline`, `tests/integration/v3` + `tests/contract`.
- Never print env, `.env` or auth headers. Avoid `rm`. Commit after each item, and keep `## Resume here` current.

## Report

`docs/microdrama-system/v3-workflow/v3-cards-REPORT.md` in the **main checkout** (not committed). First line exactly
`V3 CARDS: DONE` (or `V3 CARDS: NEEDS RULING` if any item is open). Per item: commit SHA, red test → green, and files
touched. Then the full-sweep counts, the AT-8 ×20 result, any NEEDS RULING entries, and `## Resume here`.

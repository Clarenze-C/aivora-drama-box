# Small fix: A6c qualification refusals must not exhaust notification retries (operator: Flash fix, 22 Nov)

Worktree (your cwd): `/root/AIVORA/drama-box/.scratch/a6c-prod`, branch `feat/a6c-prod`, HEAD `e871e2e`. One open BLOCKING from
Codex's check: read it in full in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a6c/CHECK.md`
(`pipeline/production.py:588`). Context: `chains/a6c/REVIEW.md`, `a6c-build-REPORT.md`, and the A6a outbox contract
(`a6a-build-REPORT.md`, `notifications/`).

**The defect:** a qualification refusal returns NOT_SENT, which consumes `attempts_used`. With the default 8 attempts and 60 s
delay, about 7 minutes of refusal dead-letters the operator's notification as ATTEMPTS_EXHAUSTED.

**Must hold after the fix:** a qualification refusal never uses up a notification's delivery attempts and never dead-letters it.
The intent stays deliverable, and goes out once the refusal clears or through the outcome A6a's contract defines for
non-consuming refusals (use it if one exists; don't invent a new state if one fits). Real transport failures still count as
before.

1. **Red first:** add a test that reproduces it (refusal held past 8 × 60 s → today ATTEMPTS_EXHAUSTED) and see it fail.
2. Smallest fix in the production composition / sender boundary. Green.
3. While working, run only the new test plus `tests/` files covering `pipeline/production.py` and `notifications/`. At the end,
   **once**: `make lint`, `tests/unit`, `tests/integration/v3 tests/contract`. Env:
   `MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
   MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`, `-p no:cacheprovider`, `--basetemp=/tmp/claude-0/a6c-flash-<lane>-basetemp`.
4. One commit on `feat/a6c-prod`: `fix(microdrama): A6c - qualification refusals no longer exhaust notification retries`.
   No rebase, amend, push, stash or `rm`, and never print env or secrets.

Report: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-fix-flash-REPORT.md` (not committed). First line
exactly `A6C FLASH FIX: DONE` (or `A6C FLASH FIX: BLOCKED` plus why). Then the commit SHA, the red→green test id, files
touched, and the final test counts.

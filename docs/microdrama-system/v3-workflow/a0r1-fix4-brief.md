# A0-R1 fix round 4 (GLM, Small): close the stuck-claim replay window — orchestrator finding

Orchestrator: Opus, 16 Nov 2026. Fix3 (`1ce19ad`) is verified: its 10 reproduction tests pass on
re-run, and `strict_finalize` is the single funnel. One gap remains, found by reading the code:

**F4 — a stuck claim replays at its own retry time.** On barrier failure, `_annotate_stuck_claim`
sets `barrier_retry_at_ms = now + STRICT_STUCK_RETRY_MS` (10 min) and stores only the outcome name.
`strict_claim` answers `in_progress` with that same `retry_at`. After it, a dead owner's marker is
reclaimable. The A0-D reconciler retries at `retry_at_ms`
(`drama-box/.../llm/reconciler.py:274`), so every barrier failure ends in a second execution of the
same paid attempt. That breaks the S4 invariant: a claim is never released without a completion record.

No Codex round: the orchestrator verifies by re-running your tests.

## Where

Worktree `/root/.claude/.claude/worktrees/a0r1-airoute`, branch `worktree-a0r1-airoute`, HEAD
`1ce19ad`. Commit on top. Never copy anything into the live `/root/.claude`. Still binding:
`a0r1-fix3-brief.md` (S1–S4) and everything it cites.

## Required behaviour

- **F4-1 The stuck marker carries the answer, and the next claimant repairs the barrier.**
  - `_annotate_stuck_claim` stores the full terminal result record (`barrier_result`), written
    durably.
  - In `strict_claim`, under the registry lock it already holds: if the marker has a
    `barrier_result` and its owner is not alive, write `done` from it (only if `done` is absent),
    clear the marker, and return `("replay", barrier_result)`. No launch.
  - If the owner is alive, answer `in_progress` with a short retry (seconds, not minutes).
  - Delete the 10-minute window: a stuck claim never becomes reclaimable by time.
- **F4-2 The owner retries the barrier before it exits.** After the single emission, if the
  barrier was unwritten, retry `strict_publish` a bounded number of times (for example 3 attempts,
  each under `STRICT_BARRIER_LOCK_S`).
  - Success clears the marker.
  - The emission count stays exactly one. Never re-emit or rewrite the result file.
- Out of scope: an owner killed mid-run with no terminal. Its dead marker stays reclaimable as the
  spec says. Do not change that.

## Rules

- **Tests first**, each red on `1ce19ad`:
  1. stuck claim, owner dead, `barrier_retry_at_ms` in the past → the next claim returns the
     owner's stored terminal as a replay, `done` now exists, and the shim was never launched;
  2. the same with `barrier_retry_at_ms` still in the future → also a replay (no `in_progress`
     wait for a dead owner);
  3. publication lock held briefly past the first barrier attempt → the owner's retry writes `done`
     and clears the marker; one emission.

  The fix3 RR3-4 test must stay green; adjust only its assertions about the retry window, and say
  so in the report.
- Fake `claude` shim only. No real `claude`, credentials, quota calls or network.
- pytest under `systemd-run --scope -p CPUQuota=45% --quiet` with
  `--basetemp=/tmp/claude-0/a0r1-fix4-basetemp`. Run the full suite once at the end. Do not edit
  `ai_route.py` while a suite run is in flight.
- Snapshot baselines for the existing roles must stay byte-identical.
- No `rm`, no stash. Never print environment variables, keys or tokens.

## Report

Append "Fix round 4" to `a0r1-build-REPORT.md`: red and green lines, node ids, the full-suite
line, judgement calls. Top marker when done: `A0-R1 FIX4: ALL DONE`. Final message: the node-id
list and the full-suite line.

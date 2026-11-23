A6C MERGE: DONE

# A6c merge report — `faffa8d` into `feat/v3-integrate2`

**Merge:** `0edddf0` (`Merge branch 'feat/a6c-prod' (A6c qualification-refusal fix) into
feat/v3-integrate2`), parents `9757d42` + `faffa8d`, base `e871e2e`. Working tree clean; no
rebase/amend/force/push/stash; no other worktree touched; no fix commits needed.

## What conflicted

Exactly one file, as the brief's `merge-tree` predicted: `microdrama/src/microdrama/notifications/sender.py`
— and within it exactly one hunk: the **module docstring**, where both sides had rewritten the
same sentence about the ambiguous-retry policy. `notifications/transport.py` auto-merged;
`pipeline/production.py` and `tests/integration/v3/test_production_composition.py` applied
cleanly from the A6c side (v3-integrate2 had not touched them since the base).

## Resolved hunk

The docstring paragraph only (`sender.py` ~lines 13–21). The resolution **keeps both sides'
behaviour descriptions** — no code line was touched by the resolution:

- v3-cards' side kept: "C2 (#475): after that ambiguity every later attempt for the intent
  carries ``possible_duplicate=True`` until a definitive outcome — the duplicate risk stays
  visible on each wire send."
- A6c's side appended: "A refusal that never reached the provider
  (``SendOutcome(consumes_attempt=False)``) records its NOT_SENT attempt but consumes no
  delivery budget — the intent stays deliverable indefinitely."

The code itself needed no manual resolution: v3-cards' `claim_next` rewrite (every post-ambiguity
attempt flagged; the `duplicate_flag_used` subquery gone) and A6c's `persist_outcome` NOT_SENT
branch (`consumes_attempt` fork + `_defer_refusal`) edit disjoint regions and both came through
the merge intact. The two fixes compose: a flagged post-ambiguity attempt that hits a
qualification refusal records its flagged NOT_SENT row (multiple flagged rows are legal since
`0070` dropped the partial unique index — `0070` is in the merged tree) and `_defer_refusal`
returns the intent to PENDING without spending budget.

**`transport.py` auto-merge checked against the v3-cards side:** both changes present and
disjoint — A6c's `SendOutcome.consumes_attempt: bool = True` (line 36) and C10/#476d's
`payload.get("ok") is not True` in `TelegramTransport` (line 182).

## Tests run

| Stage | Command | Result |
|---|---|---|
| Red→green, A6c's `test_a_refusal_held_past_the_whole_attempt_budget_never_dead_letters_the_intent` + #475's `test_429_on_the_flagged_retry_every_later_attempt_stays_flagged` | pytest, both node ids | **2 passed** (10.08 s) |
| Every test file importing `notifications.sender`/`transport` (grep: `test_a6a_at13`, `test_notification_messages`, `test_notification_recovery`, `test_notification_sender`, `test_outbox_fanout`, `test_production_composition`) | pytest, six files | **95 passed** (2:32) |
| `make lint` | `ruff check` + `ruff format --check` | **clean** — All checks passed; 712 files already formatted |
| `tests/unit` (once, CPUQuota 45%) | pytest | **3352 passed, 2 warnings** (1:01:19) |
| `tests/integration/v3` + `tests/contract` (once, CPUQuota 45%) | pytest | **1056 passed** (20:26) |

All pytest runs used the offline test env (`OFFLINE_MOCK`, paid/cloud/public all false),
`-p no:cacheprovider`, `--basetemp=/tmp/claude-0/a6c-merge-<lane>-basetemp`. No fix round
happened, so no failing-test re-run was needed. The runner's verify re-runs pipeline, v3-pilot
and AT-8 ×20 (not run here, per the brief).

Operational note: the background wrapper around the sweep was killed twice at its 10-minute
default time limit; the transient `systemd-run` service it launched survived both times, so the
suites themselves never stopped — the counts above are the completed runs.

## Acceptance tests

- **AT-1 PASS** — `git log --merges --first-parent --format=%s 9757d42..HEAD` lists exactly one
  merge (feat/a6c-prod); `git merge-base --is-ancestor faffa8d HEAD` holds.
- **AT-2 PASS** — A6c's red→green test and #475's red→green test both pass on the merged tree
  (see the 2-passed row).
- **AT-3 PASS** — `make lint` clean; `tests/unit` 3352 green; `tests/integration/v3` +
  `tests/contract` 1056 green with **zero** failures — AT-8
  (`test_at8_isolation_two_processes_serve_their_own_queues`) was not even red this run, so no
  waiver was needed.
- **AT-4 PASS** — `git show --remerge-diff 0edddf0` touches only
  `microdrama/src/microdrama/notifications/sender.py`, 1 insertion / 6 deletions, the single
  docstring hunk explained above; `transport.py` was auto-merged and appears in no remerge-diff.

## NEEDS RULING

None.

## Resume here

Done. Merge `0edddf0` on `feat/v3-integrate2` (`HEAD`), tree clean, not pushed (the runner
pushes). Both behaviours verified on the merged tree: #475's persistent duplicate flag and A6c's
non-consuming qualification refusal. Next: the runner's verify step (full sweep incl. pipeline,
v3-pilot, AT-8 ×20), then the chain proceeds.

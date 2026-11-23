# V1-LOCKFIX (GLM, Small): fix known lock-order defects K1, K1b, K2, K3

Orchestrator: Opus, 17 Nov 2026. Normative: `LOCK-ORDER.md` **v1.3** §5 (the known-defects list)
and §10 (rulings B-1, B-2). This package changes **lock order only**: no other behaviour, data or API
changes. **Base: `2d7ee72`.** The orchestrator closed A2 fix round 1 there under the round budget,
and A2R-15 went to a Mission Control card, so `a2-fix1-REPORT.md` will not carry a DONE marker. Do not
work on A2R-15. Record the base in your report.

## Where

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`. Commit on top;
never amend; never stage the `.venv` symlink. **Leave the uncommitted edit to
`microdrama/tests/integration/v3/test_budget_hierarchy.py` untouched and unstaged.** It is the
parked A2R-15 work. Stage your own paths by name and never use `git add -A` or `git commit -a`. **If `v1-lockfix-REPORT.md` exists, resume from its
"Resume here".** Write that report early and update "Resume here" before every commit.

## The four defects (LOCK-ORDER §5)

| Id | Path | Fix |
|---|---|---|
| K1 | `IdentityLocks.create_lock` (`identity_lock.py:116,242`) vs `StoryService._claim_episode` (`story/service.py:746`) | Resolve the immutable season, then take the season row before any episode row, in both. This includes the review caller's first episode lock. |
| K1b | `ReferencesService._claim` | Same as K1: season row before the episode row |
| K2 | publishing submit and poll-outcome transactions (`publishing/service.py:775,896`) | Episode row first, then `platform_posts` |
| K3 | `PublishingService._rearm_absent → resubmit_allowed → _lock_linked` | Plan-first: derive the `md-job` / `md-reservation` keys from the post's job, take the 6a advisories before any 6c `provider_operations` row, then lock the operation |

## Rules

- **Tests first, one race test per defect**, each red before its fix:
  - K1: episode-1 approval vs episode-2 claim on one season;
  - K1b: a reference claim vs a K1 caller on one season;
  - K2: submit or poll outcome vs an episode-first writer;
  - K3: rearm vs `begin` on one job.

  Use real PostgreSQL with two or more connections and a bounded `lock_timeout`. The red signature is
  a deadlock (40P01) or a lock timeout; the green is both sides completing. Put the start barrier
  before the first lock, never inside a serialized section. Red runs use a WIP commit on a scratch
  branch, never a stash.
- **Registry:** remove the K1, K1b, K2 and K3 entries from `tests/lock_tracer.py` (A2 fix round 1 renamed
  the two pending entries to `K1b` / `K3`), so that
  enforce mode raises on any regression. Then run the touched modules' unit and integration suites
  with the tracer in enforce mode: green, with no new registry entries.
- Offline env vars, `env PATH="/usr/sbin:$PATH"`, `systemd-run --scope -p CPUQuota=45% --quiet` and
  `--basetemp=/tmp/claude-0/v1-lockfix-basetemp`. Each command under 10 minutes. `make lint` before
  every commit. No full `make check`: the orchestrator runs the gate.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens.
- At the z.ai limit: commit green work and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v1-lockfix-REPORT.md`, with:
- per-defect commits;
- red and green lines;
- exact pytest node ids for the orchestrator to re-run;
- the registry entries removed;
- the tracer-enforce suite lines;
- deviations;
- "Resume here".

Top marker when done: `V1-LOCKFIX: ALL DONE`. Final message: one line per defect, then the node-id
list.

# B5: one order-dependent red that the chain's verify found (smallest fix)

Orchestrator: Opus, 29 Nov 2026 ~07:30Z, under the operator's full autonomy.

- **Worktree:** `/root/AIVORA/drama-box/.scratch/b5-lock`, branch `feat/b5-lock`. Record `git rev-parse HEAD` (the
  B5 build head) as the base.

## The red

The chain's last verify command (`tests/integration/v3 tests/contract`, see `chains/b5.toml`) failed **twice, the
same way** (29 Nov 03:53Z and 07:21Z), each time `2 failed, 1989 passed`:

```
FAILED tests/integration/v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire[after-intent-SWEEP_RUNNING]
FAILED tests/integration/v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire[after-effect-SWEEP_DONE]
E  AssertionError: assert 'w12-gpu-janitor' in []
E   where [] = FireReport(fired=[], skipped=[], errors=[], enqueued_jobs=0,
E              actions={'recovery': [{'effect': 'gpu_janitor_sweep', 'period': '2993220', 'completed': True}]}).fired
```

- Run **alone** on the same head, all three cases of that test pass (29 s).
- B4's chain (`73cd50e`) ran the same verify command green. The test file was last changed in A6b.
- Log: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b5/VERIFY-build.log` (around lines 230–541).
- **So it is order-dependent:** something B5 added (a test, a fixture, a module-level registration, a schedule or a
  shared DB/state row) changes what the scheduler fires when the full directory runs. B5's only production change near
  scheduling is `pipeline/production.py` (registers the STORY LOCK handler and B5 prompts); check whether any B5 code
  registers schedules, mutates a module-level registry, or leaves rows/claims that outlive a test.

## Do

1. **Reproduce in order:** run `tests/integration/v3` (or the smallest ordered subset that reproduces it: bisect
   by file with `pytest <file A> tests/integration/v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire`)
   and name the B5 test or code that causes it. Confirm the same subset is green on `73cd50e` (B4) with a
   `git -C /root/AIVORA/drama-box archive 73cd50e` export, not by checking out.
2. **Root-cause it.** If B5 production code leaks state (a global registry, a schedule registration), fix the
   production code. If a B5 test or fixture leaks state, fix that test's isolation. Never edit
   `test_scheduler_recovery.py`'s assertions, never mark it xfail/skip, never reorder tests to hide it.
3. **Smallest diff, one commit:** `fix(microdrama): b5 - <what leaked> (verify order-dependent red)`.

## Tests

Run only: the reproducing ordered subset (red before, green after), the B5 test file(s) you touch, and
`tests/integration/v3/test_scheduler_recovery.py`. Run under `systemd-run -p CPUQuota=45%` with basetemp
`/tmp/claude-0/b5-verify-regress-basetemp`. **Do NOT run the full suite or `make check`:** the chain's verify runs it
after you.

## Safety

Offline/mock only; no `rm`, no stash, no push; never print env or secrets; change only files under `microdrama/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-verify-regress-REPORT.md` (main checkout, not
committed). **First line:** `B5 VERIFY REGRESSION: FIXED`, or `B5 VERIFY REGRESSION: NEEDS RULING` + why. Then, under
half a page: base and head SHAs; the polluter (file:line) and why it breaks the scheduler test; the change; the
reproducing subset red before / green after, and green on `73cd50e`.

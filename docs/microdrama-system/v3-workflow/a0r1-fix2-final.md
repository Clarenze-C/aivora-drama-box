**A0-R1 fix round 2 complete** — commit `f24de0a` on `worktree-a0r1-airoute` (red `15 failed in 68.07s` on `b9137f8` → green `15 passed`, full suite **`122 passed in 313.48s`**, R1d snapshot baselines byte-identical).

- **RR2-1** — owner records its result path in the `.running` claim; an observer supplying it is refused before any write (exit 2, journal only); the owner's `SUCCEEDED` survives.
- **RR2-2** — `StrictEvidence` accumulator collects isolation evidence as lines arrive, evaluated on every exit path; an established violation wins (ISOLATION_VIOLATION, output discarded) over parse failure, deadline and cancellation.
- **RR2-3** — deadline created before the prompt read (select-bounded stdin), registry `flock` via `LOCK_NB` bounded retry, every quota read carries the remaining deadline, and expiry yields `DEADLINE` — never `REFUSED`/`QUOTA_UNREADABLE`.
- **RR2-4** — a corrupt stream line is sticky (raw line kept) → durable `PARSE_ERROR`, never `SUCCEEDED` (supersedes r1a's `cli_error` expectation, judgement call 2).
- **RR2-5** — `_open_exclusive` fstats (regular, `nlink==1`, owner) before `ftruncate`; a planted hard link keeps its content.
- **RR2-6** — the remote-policy identity binds the resolved cache path and the confirmed resolution rule (`resolution_rule` added to models.json, null = fail closed); changing either refuses.
- **RR2-7** — `quota_file` deleted from code and models.json; tests inject the reader via a bootstrap module monkeypatching `ai_route.claude_quota`; production always calls the real reader.

Scripts: `test_goldfish.py` ALL PASS; `test_guards.py`/`test_observability.py` fail with per-run timing shapes, parity re-verified against pristine `main` @ `02b361a` under identical conditions (pre-existing, per fix1 judgement call 14).

Report: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a0r1-build-REPORT.md` ("Fix round 2" section, banner `A0-R1 FIX2: ALL DONE`; 9 judgement calls recorded, including the truncated-stream refinement to RR2-2 and one discarded mid-edit suite run).

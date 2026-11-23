# A0-R1 fix round 2 (GLM): Codex round-2 findings RR2-1..RR2-7

Orchestrator: Opus, 16 Nov 2026 17:10Z. Codex re-reviewed fix round 1 (`02af779..b9137f8`):
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a0r1-r2.md`. Verdict:
FIX-REQUIRED, 3 BLOCKING (RR2-1..3) + 4 SHOULD-FIX (RR2-4..7).

**All seven are accepted. Each finding's "Fix" line in that review is binding.** Still binding:
`a0r1-fix1-brief.md` and `a0r1-build-brief.md` (same folder), and spec `phase-A0-spec.md` v0.4 §3.
This is the last fix round before the final scoped re-review, so close each finding completely.

## Where

- Worktree `/root/.claude/.claude/worktrees/a0r1-airoute`, branch `worktree-a0r1-airoute`, HEAD `b9137f8`.
- Commit on top. Never copy anything into the live `/root/.claude`.
- `scripts/tests/ai_route/test_zz_dbg.py` is an untracked leftover: leave it untracked, don't commit it.

## Rulings

1. **RR2-1 (observer writes):** the owner records its own result path in the `.running` claim. A
   duplicate observer must supply a result path different from the owner's and is refused before any
   write if it does not. Observers never write or unlink the owner's result file or any registry file.
   Test: owner publishes `SUCCEEDED` after the observer's claim check; the owner's file still reads
   `SUCCEEDED` afterwards.
2. **RR2-2 (isolation precedence):** collect isolation evidence (init event, tools, MCP servers, tool
   calls) in its own accumulator as lines arrive, independent of field parsing. Evaluate it on every
   exit path: parse failure, deadline, cancellation, non-zero exit, success. A known violation always wins
   → `ISOLATION_VIOLATION`, output discarded (no `result_text`). Tests: valid init exposing `Bash` +
   invalid cost; the same evidence followed by a deadline; the same followed by cancellation.
3. **RR2-3 (deadline covers everything):** create the deadline before the first blocking step (prompt
   input included). The registry `flock` is acquired with a bounded retry (`LOCK_NB` + sleep slices
   within the remaining time). Every quota read takes the remaining deadline. Check expiry before choosing
   any terminal outcome, so an expired deadline yields `DEADLINE`, never `REFUSED/QUOTA_UNREADABLE`.
   Tests: lock held past the deadline; quota read crossing the deadline; slow prompt input.
4. **RR2-4 (corrupt stream):** a JSON decoding failure on any stream line sets a sticky parse-failure
   flag and keeps the raw line. The terminal outcome is `PARSE_ERROR` (subject to rule 2's isolation
   precedence), never `SUCCEEDED`. Test: valid init + malformed line + success terminal.
5. **RR2-5 (hard links):** open without `O_TRUNC`, `fstat` the descriptor (regular file, `st_nlink == 1`,
   owner), then `ftruncate`. Or refuse `EEXIST` outright. Test: a planted hard link keeps its content.
6. **RR2-6 (policy identity):** the remote-policy identity hashes the source name, the absence rule,
   the resolved cache path and the resolution rule. Changing any of them changes the identity, and an
   unqualified identity refuses. Test: changing only the cache path changes the identity and refuses.
7. **RR2-7 (quota seam):** delete the `quota_file` branch from the production code path and from
   `models.json`. Tests inject the quota reader through a module seam (monkeypatch or a test-only
   bootstrap module that production never imports). Test: production config carries no `quota_file`
   key, and the reader in production is the real reader.

## Rules

- **Tests first:** each RR2 gets a test that fails on `b9137f8`. Record the red summary line, then fix.
- Fake `claude` shim only. No real `claude`, credentials, quota calls or network. Never weaken a check
  behind a test seam. (Codex noted a harness check reached the production quota readers; make sure your
  tests never do.)
- Run pytest under `systemd-run --scope -p CPUQuota=45% --quiet` with
  `--basetemp=/tmp/claude-0/a0r1-fix2-basetemp`.
- Run the three existing scripts (`test_guards.py`, `test_goldfish.py`, `test_observability.py`) and
  record the results. Pre-existing `main` failures: show parity with pristine `main`, don't fix them.
- RR-12's snapshot baselines must stay byte-identical for every existing role; if one changes, stop and
  explain why in the report.
- No deletion commands (`rm`); overwrite files instead. Never print environment variables, keys or tokens.

## Pace

- At the z.ai limit or a 429: commit green work, list anything uncommitted in the report, update
  "Resume here". **Never leave work only in a stash.**

## Report

Append a "Fix round 2" section to
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a0r1-build-REPORT.md`:
- one row per RR2: commit, red/green lines;
- the full-suite summary line and the three scripts' results;
- any judgement calls.

When every RR2 is done: put `A0-R1 FIX2: ALL DONE` at the top of the report.

Final message: one line per RR2, then the report path.

# A0-R1 fix round 3 (GLM): Codex R3 findings RR3-1..RR3-5 — one structural fix, no more patches

Orchestrator: Opus, 16 Nov 2026. Codex round 3 on `f24de0a`:
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a0r1-r3.md`. RR2-4, RR2-5 and
RR2-7 are CLOSED. RR3-1..RR3-4 are BLOCKING and RR3-5 is SHOULD-FIX. **All are accepted.** This is
the last round: no Codex round 4. **The orchestrator verifies by re-running your tests**, so every
Codex reproduction must exist as a test.

Why this round is structural: three rounds closed findings one exit path at a time, and each round
opened another path (RR3-4 is new in fix2). Fix the shape, not the next path.

Still binding: `a0r1-fix2-brief.md`, `a0r1-fix1-brief.md`, `a0r1-build-brief.md`, spec
`phase-A0-spec.md` v0.4 §3. **Fix2 ruling 3 stands as written:** expiry is checked before *any*
terminal outcome, post-run reads included. Report judgement call 4 is overruled.

## Where

Worktree `/root/.claude/.claude/worktrees/a0r1-airoute`, branch `worktree-a0r1-airoute`, HEAD
`f24de0a`. Commit on top. Never copy anything into the live `/root/.claude`.

## The required shape (S1–S4)

- **S1 One output guard, at startup.** Before reading the prompt or doing anything else, validate the
  `--result-json` path once:
  - resolve it (`realpath`) and refuse if it is inside the registry directory, or the same file
    (`os.path.samefile` / inode) as any registry file or any owner's recorded result path;
  - keep RR-13 / RR2-5's create rules.
  Every later result write goes through one function that re-checks this, **including pre-claim
  outputs such as the prompt-timeout result** (RR3-1, both variants).
- **S2 One finalize funnel.** Every exit path (pre-claim, claim refusal, run, post-run, cancellation,
  publication) builds an outcome record and calls a single `finalize()`. `finalize()` alone:
  - picks the terminal by fixed precedence: `ISOLATION_VIOLATION` > `DEADLINE` > `CANCELLED` >
    `PARSE_ERROR` > `CAP_EXCEEDED` / `CLI_ERROR` > `SUCCEEDED`;
  - checks the monotonic deadline **at selection time, after every read** (RR3-3);
  - emits exactly once. Nothing else writes a terminal.
- **S3 Positive isolation evidence stands alone.** Any collected rogue tool call or MCP use is a
  violation whether or not an init event arrived. A truncated stream only suppresses the
  *missing-init* assertion (RR3-2).
- **S4 Replay barrier before emission.**
  - Once the model process was launched, the completion record is made durable (written and fsynced
    under the registry lock) **before** `finalize()` emits.
  - The registry lock for that write has its own short bound, not the operation deadline.
  - If the barrier cannot be written, the `.running` claim is **left in place** so dedupe still blocks
    a replay, and the emitted terminal says so.
  - A publication timeout never re-enters terminal emission (RR3-4).
  - Invariant: a claim is never released without a completion record.
- **RR3-5 policy identity.** For every remote-policy source, present or absent, bind the actual
  resolved path (`realpath`) and both rules (absence and resolution). Changing any of them changes the
  identity and refuses.

## Rules

- **Tests first.** One test per Codex reproduction, each red on `f24de0a`:
  - pre-claim prompt-timeout overwriting an owner's `SUCCEEDED`;
  - observer output set to the registry's `1.json`;
  - a `Bash` tool call without init, then a deadline, and the same then cancellation;
  - a post-run quota read crossing the deadline;
  - the publication lock held through expiry (assert: one emission, a completion record or a retained
    claim, and no replay possible);
  - present-cache path change; resolution-rule change; two different actual resolutions.

  Also add an invariant test: every terminal goes through `finalize()` (e.g. patch it and assert
  emission counts across all exit paths).
- Fake `claude` shim only. No real `claude`, credentials, quota calls or network. Tests never reach
  the production quota readers.
- pytest under `systemd-run --scope -p CPUQuota=45% --quiet` with
  `--basetemp=/tmp/claude-0/a0r1-fix3-basetemp`. Run the full suite and the three existing scripts,
  with parity against pristine `main` for failures that already exist there.
- Snapshot baselines for the existing roles must stay byte-identical.
- No `rm`, no stash. Never print environment variables, keys or tokens. At the z.ai limit: commit green
  work and update "Resume here".

## Report

Append "Fix round 3" to `a0r1-build-REPORT.md`:
- one row per RR3 with commit and red/green lines, and the exact pytest node ids so the orchestrator
  can re-run them;
- a short map of every exit path → `finalize()`;
- judgement calls.

Top marker when done: `A0-R1 FIX3: ALL DONE`. Final message: one line per RR3, the node-id list, then
the report path.

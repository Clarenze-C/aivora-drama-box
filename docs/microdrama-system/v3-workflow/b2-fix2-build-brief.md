# B2 fix2: the check's six open BLOCKING findings (one scoped round)

Orchestrator: Opus, 24 Nov 2026 ~18:00Z. The operator granted full autonomy for phase B (24 Nov 16:20Z). The rule
recorded in `DECISIONS.md`: when a BLOCKING finding on a data-loss path is still open after the check, one extra fix
round runs, then the package ships and the rest becomes cards. Codex's check of chain `dramabox-b2`
(`chains/b2/CHECK.md`) left six BLOCKING findings open. Two of them lose data: F2 (a provider call is left `SUBMITTED`)
and F5 (a revise note is dropped). This round fixes exactly these six findings. Nothing else.

- Worktree: `/root/AIVORA/drama-box/.scratch/b2-intake`, branch `feat/b2-intake`.
- Base: `c93e464`. Check it with `git rev-parse HEAD` and record it in the report.
- Context:
  - `chains/b2/FIX1_FINAL.md` says what fix1 did for each finding;
  - `B2-design-note.md` (main checkout, `v3-workflow/`) pins B2's design;
  - `phase-B-spec.md` §4.1 (around line 263) and the Revise row (around line 294).

## The findings (verbatim from `chains/b2/CHECK.md`) and what "fixed" means

**F1 `microdrama/src/microdrama/pipeline/handlers.py:648`.** The gateway still keeps results in worker-local memory. If
the staging worker restarts after it submits a proposal call, the replacement worker cannot poll the result. The job
enters `NEEDS_RECONCILIATION` and LOCK stays closed.
- **Fixed means:** a fresh worker that the same composition builds can poll an invocation an earlier worker submitted,
  and gets its result.
- Two ways qualify:
  - the staging gateway's result is a pure function of the frozen request, so a poll recomputes it;
  - the result is stored durably.
- A worker-local dict must not be the only copy.
- **Test:** worker A's composition submits. Throw that composition away and build a new one (worker B), then run the
  job. It completes and LOCK opens, with no `NEEDS_RECONCILIATION`.

**F2 `handlers.py:673`.** The new admission fence also runs before polling an existing call. When the content revision
moves during the wait, the worker cancels the job before collecting the result. That leaves the provider operation
`SUBMITTED` and its result unsettled.
- **Fixed means:**
  - An in-flight call is polled and settled first: the provider operation leaves `SUBMITTED` with its outcome and its
    cost recorded.
  - Then the fence decides. If the content moved, the late result is refused: no proposal is written, no new attempt
    starts, and the job ends cancelled or superseded, as fix1 intended.
  - The fence still runs before every NEW attempt (begin/rearm), so fix1's guarantee stays.
- **Tests:**
  - (a) Move the content revision during the wait. The provider operation is settled (not `SUBMITTED`), no proposal is
    written, there is no second LLM call, and the job reaches its terminal state.
  - (b) Fix1's test (a repair attempt on moved content is refused before it starts) still passes.

**F3 `microdrama/src/microdrama/pipeline/mocks.py:131`.** The mock reads the first episode-count phrase anywhere in the
request. A valid intake idea containing `requested episode count: 20`, with a selected count of 24, produces two
20-episode proposals on all three attempts. The job fails and LOCK stays closed.
- **Fixed means:** the mock reads the selected count from the field or line the prompt renders for it, not from the
  operator's free text.
- **Test:** an idea containing `requested episode count: 20` with a selected count of 24 gives proposals of 24 episodes.
  The job succeeds and LOCK opens.

**F4 `mocks.py:134`.** The two default staging proposals share the same premise, escalation and ending. Slot numbers
make their hashes differ, so LOCK opens with only one substantive option.
- **Fixed means:**
  - (i) The default mock proposals differ in premise, escalation and ending.
  - (ii) The fix1 distinctness check (`story_v3/propose.py` ~138) normalises slot labels, slot numbers and minted ids
    before it compares. Two proposals that differ only by those are rejected as "not materially distinct".
- **Tests:**
  - the default staging round passes the check;
  - a round whose proposals differ only by slot number or label is rejected and repaired.

**F5 `microdrama/src/microdrama/story_v3/propose.py:198`.** A Revise with 17 notes now completes, but the saved round
drops the 17th note reference. Normalised keys such as `raise-stakes` also fail to identify the stored `Raise Stakes`
note by its key.
- **Fixed means:** no note is ever dropped silently.
  - **Ruling (Opus):** the spec sets no note cap. It says ≥1 note, and the round carries the refs that produced it. The
    contract caps `revision_note_refs` at 16. Keep the contract as it is, and enforce the cap at the Revise command
    boundary. A Revise with more than 16 notes is refused before anything commits:
    - the activation stays open;
    - no job is enqueued;
    - the validation error names the limit.
  - Every saved ref must resolve to its stored note. Store the ref→note-key mapping in the round, or resolve it with
    the same normalisation, so that `raise-stakes` resolves to `Raise Stakes` and suffixed duplicates resolve too.
  - Record the limit in `B2-design-note.md`.
  - If the cap turns out to live in a contract that B2 does not own and cannot read at the command, stop with NEEDS
    RULING.
- **Tests:**
  - 17 notes are refused, and the state is unchanged;
  - 16 notes save all 16 refs, and each one resolves;
  - `raise-stakes` resolves to `Raise Stakes`;
  - two notes keyed `Raise Stakes` resolve to the two different notes.

**F6 `propose.py:309`.** A targeted Revise call that was already frozen before the fix re-renders with new target text
under the same prompt pin and logical call id. The request hash changes, so replay fails before it polls the existing
call.
- **Fixed means:** the same prompt pin plus the same logical call id always renders the same request bytes (OB-3).
- Two ways qualify:
  - (a) Make fix1's target-aware Revise render a new registered prompt version. A job pinned to the old version renders
    the old text; new jobs pin the new version.
  - (b) Replay of an existing call uses the persisted frozen request and does not re-render.
- Pick the one that fits how B2 implements OB-3, and note the choice in `B2-design-note.md`.
- **Test:** a job pinned to the pre-fix1 render has a frozen targeted-Revise call. It replays, polls the existing call
  and completes, with no hash mismatch. A new Revise job carries the target text.

## Rules

- **Tests:** red first, then green. Run only the targeted tests while you work. Find them with grep: the story_v3
  propose, commands and handler tests, the mocks tests, and the B2 tests named in `FIX1_FINAL.md`.
  - **Do NOT run `make check` or the full suite.** The chain's verify step runs it after you.
  - basetemp: `/tmp/claude-0/b2-fix2-basetemp`, an absolute path.
- **Fixes:**
  - No regressions to fix1's twelve fixes (`FIX1_FINAL.md`).
  - No new features.
  - No migrations. If a fix seems to need one, stop with NEEDS RULING.
- **Commit:** one commit, `fix(microdrama): b2 fix2 - the check's six BLOCKING findings`.
- **Safety:**
  - offline/mock only;
  - never print env, `.env` files, keys, tokens or DSNs;
  - no `rm`, no stash, no push;
  - change only files under `microdrama/`, plus the design note and the report.
- **Design note:** update `B2-design-note.md` where behaviour changes (F1, F2, F5, F6), and list each edit in the
  report.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-fix2-REPORT.md` (main checkout, not committed).

- **First line:** `B2 FIX2: DONE` (or `B2 FIX2: NEEDS RULING` plus why).
- **Then:**
  - the base and head SHAs;
  - for each finding: what changed (file:line), the red failure message and the green test name;
  - the design-note edits;
  - any open question.

Keep it under one page.

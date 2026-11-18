# A4 build (GLM): approval supersession, `effective_approval`, the amendment coordinator, impact, Confirm

Orchestrator: Opus, 18 Nov 2026.
- **Base:** the A3 ship head on `feat/a0d-gateway`: A3 build `86f6e2e` plus its fix round. Record the
  exact SHA in the report.
- **Design note:** for A4 it is written **with the diff** (phase-A spec §10). There is no separate
  critique. You write the note first, in package P0, and the build's one Codex review covers the
  note and the code together.
- **Risk:** this is a safety path. Authority readers decide what may be published, so correctness
  beats speed.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:

1. **`phase-A-spec.md`**:
   - §7.2 (supersession), §7.3 (the coordinator), §7.4 (cancellation, which A3 built), §6 (lock
     order);
   - §10's A4 row: "Supersession + `effective_approval` in every authority reader; coordinator,
     impact, Confirm";
   - §11's **A-T12b**: the supersession reader in every authority path; queued publication
     invalidated; Confirm revalidation (stale impact refused); published media untouched;
     rollback on failure.

   §10 also requires rollback, race and published-immutability tests.
2. **`SPEC-v3.md` §12.6** (Amendment, V3C-27): phase A owns the coordinator, phase F the
   integration. Build only phase A's part.
3. **`codex-a-critique.md`** (the finding near line 100, and line 134's inventory): the authority
   readers are `references.identity_lock`, `qa.repairs`,
   `publishing.metadata.load_approved_metadata`, publishing admission,
   `memberships.catalog._require_approval` and qualification, plus the UI's reads. Supersession
   must change their authority checks, not merely what the UI shows.
4. **`LOCK-ORDER.md` v1.3**: binding for every transaction you write or touch. It wins over any
   other text. It has **no A4 rows yet**: your note proposes them (see P0).
5. **`A3-design-note.md` v1.3**:
   - §3.3, especially **OQ-1**: an amendment's computed closure must bump every episode track whose
     work it invalidates.
   - §4 / §6 / §6.1: `cancel_in`, the enumerated cancellable statuses, `rewind_for_amendment`, and
     "Amendment consumers (A4)", which says the A4 apply calls `cancel_in` per job, in id order,
     under its already-held track FOR UPDATE.
   - `a3-build-REPORT.md`: the A3 transaction inventory and deviations.
6. Supporting:
   - `A1-design-note.md` v1.4: approval events, the decision transaction, human sessions and CSRF,
     the handler registry, `require_workflow`.
   - `A2-design-note.md` v1.5: **budget** cap amendments, which are a different thing from content
     amendments. Do not merge or reuse their tables.

If anything is impossible against the code, stop at a red test and explain it in the report. Do not
redesign phase A.

## Packages (commit each one; never amend)

- **P0: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/A4-design-note.md`**
  (≤ 400 lines), written before any code. It lives in the **main checkout** beside the other
  notes, like this report. **Do not commit it there.** The orchestrator commits docs in the main
  checkout. Your commits are code, in the worktree only. The note contains:
  - **Migration plan:** A4 starts at **0036**. Name each migration and its tables, CHECKs and
    append-only triggers.
  - **`effective_approval(tx, gate, scope)` contract:** it returns the latest non-superseded
    approval. V1 approvals are never superseded, so V1 behaviour is byte-for-byte unchanged.
  - **Authority-reader inventory:** every reader from input 3 plus any you find, each with its
    `file:line`, its current check, and its replacement. Grep for every read of approval events or
    gate approvals; missing one is the main risk.
  - **The coordinator:**
    - the `amendments` row;
    - the `DependencyProvider` registry, which in phase A wraps `targeted_invalidation` and
      `invalidated_shot_ids`;
    - closure computation, including OQ-1;
    - the cost estimate;
    - the exact canonical bytes that `impact_sha256` covers.
  - **Confirm:** the human session + CSRF + the shown `impact_sha256` + scope revision, all
    revalidated inside the apply transaction. A stale impact is refused.
  - **Apply:** one transaction in the §7.3 order:
    1. bump `content_revision`;
    2. write supersessions;
    3. fence: `cancel_in` for queued and waiting V3 jobs **and queued continuations**, and
       invalidate queued publication submissions;
    4. emit `amendment.applied`.

    Published media is never touched. Any failure rolls back everything.
  - **§ Lock order:** every A4 transaction placed in LOCK-ORDER v1.3's ranks, lock by lock (rank,
    lock id, mode). End with **proposed LOCK-ORDER rows** for the orchestrator to merge as v1.4.
    State how the apply transaction orders against A3's admission, its sweep, and
    `rewind_for_amendment`.
  - **Test plan:** each test → its A-T12b clause, and the race barrier placement.
  - **Open questions**, if any. Do not block on them: choose the conservative reading and record
    it.
- **P1:** the migration(s) from 0036, with contract rows, drift-free. A-T16-style upgrade on a
  populated database at the 0035 head.
- **P2:** `effective_approval` and its use in **every** authority reader in the inventory. Include
  V1 unchanged-proof tests (a V1 approval is still authoritative through every reader).
- **P3:** the coordinator: the registry, the closure (OQ-1), the cost estimate, `impact_sha256`,
  and the `amendments` record.
- **P4:** Confirm and apply: the command path (no UI screens; A5 builds those), the apply
  transaction, the `amendment.applied` event, and rollback on failure.
- **P5:** A-T12b in full, plus these races, with real connections, a bounded `lock_timeout`, and
  start barriers before the first lock:
  - Confirm against worker admission;
  - Confirm against a concurrent approval;
  - two Confirms on one scope;
  - Confirm against `rewind_for_amendment`.

  Also:
  - the published-immutability test;
  - a rollback-on-failure test (inject a failure after step 2, then assert nothing persisted).

**Not in A4:**
- the UI screens (A5);
- the outbox fan-out (A6a);
- phase F's integration of amendments;
- any change to A2's budget cap amendments.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, on top of the A3
ship head.
- Commit on top. Never amend. Never stage the `.venv` symlink or the untracked `test_zz_probe.py`.
- Never touch the bytes of 0001–0035.

**Resume:** write `a4-build-REPORT.md` first, with a "Resume here", and update it before every
commit. If it exists, resume from it.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on a
  scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests (the new tests plus the test files of the code you
  touched). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** the whole `tests/integration/v3` directory, `tests/contract`, the unit
  subsets you touched, and `make lint`. Do not run the full `make check` or `make pilot`; the
  orchestrator runs the gate.
- Race tests must not run while other heavy test loads run.
- Real PostgreSQL. The offline env vars, `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and `--basetemp=/tmp/claude-0/a4-build-basetemp`.
  Each command under 10 minutes. No interactive pytest flags. `make lint` before every commit.
- The tracer stays in enforce mode. Add a registry entry only if it is scoped to one call site and
  justified in the note. A blanket entry is a defect.
- Offline only. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md`, containing:
- a status table per package (commit);
- red and green lines with exact node ids;
- the transaction inventory with lock sequences;
- the V1 unchanged-proof list;
- registry entries added;
- deviations;
- pending-ruling items;
- "Resume here".

Top marker when done: `A4: ALL PACKAGES DONE`. Final message: one line per package (commit and
what it proved), then the final test counts.

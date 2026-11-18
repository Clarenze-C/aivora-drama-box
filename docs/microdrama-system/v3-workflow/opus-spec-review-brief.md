# Opus review of the Phase @P@ spec (read-only, one spec per job)

Orchestrator: Opus, 18 Nov 2026. You review **`phase-@P@-spec.md`** only.

**Output:** `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/opus-review-phase-@P@.md`.
- Create it first, with the skeleton from "Output format", before you read anything else.
- Add findings as you go, so a budget stop still leaves usable results.
- When you finish, make its top line `OPUS REVIEW @P@: DONE`.

## Why this review

| Phase | Spec | Written by | Last check |
|-------|------|------------|------------|
| B | v0.6 | v0.1–v0.3 by Opus (11 Nov); v0.4–v0.6 by GLM | Codex r3: APPROVE |
| C | v0.4.1 | GLM (13–14 Nov weekend runbook) | Codex r3: APPROVE-WITH-CHANGES, then PC6-1 applied |
| E | v0.4 | GLM (14 Nov) | Codex r3: APPROVE |
| F | v0.4 | GLM (13–14 Nov) | Codex round 2: REWORK (9 of 17 closed, 8 PARTIAL); rulings applied as v0.4; **no round 3** |
| G | v0.4 | GLM (14 Nov) | Codex r3: APPROVE |

GLM also made the rulings on Goldfish's and Codex's findings. **These specs predate Phase A's final
design:**
- `A1-design-note.md` v1.4, `A2-design-note.md` v1.5, `A3-design-note.md` v1.3 and `LOCK-ORDER.md`
  v1.3 all landed after them.
- A0–A2 are built and gated at commit `7d580fc`; A3 is building now.

**Your job:** catch what would cause a wrong build or a fix round later, and propose scope cuts that
bring completion closer. Don't redo Codex's or Goldfish's work: a closed finding stays closed unless
its fix is wrong.

## What to check, in priority order

1. **Fit with Phase A as designed and built.** Every interface the spec assumes must exist in that
   shape:
   - job kinds and queues; per-queue workers;
   - gateway and `LlmStep` calls;
   - gate types and the two-track state model;
   - budget reservation, caps and `forecast_gate_blockers`;
   - the revision fence (`fence` / `fence_classify`), cancellation and stale quarantine;
   - the amendment coordinator, the outbox and the scheduler.

   Every new transaction must fit the LOCK-ORDER v1.3 ranks. For A4–A6, which aren't built yet,
   check against `phase-A-spec.md` and SPEC-v3.
2. **Hand-offs.** What this phase consumes from the phase before it, and what it emits for the
   next, must line up with `SPEC-v3.md` (the binding master) and with the neighbour specs. Read only
   the neighbours' interface sections. D has no spec yet: use SPEC-v3's Phase D row and its sections.
3. **GLM's rulings** (`phase-@p@-*-rulings.md`). Re-check the ones that decide product behaviour,
   money, safety or data loss. Name any you would rule differently, and say why.
4. **Scope.** Find what goes beyond SPEC-v3 and the operator's 10 workflow steps, or what could
   wait until after the first pilot without breaking a gate. Propose cuts; the operator decides.
5. **Acceptance tests.** Each must be concrete, runnable offline, and have an oracle nobody can
   argue about later. A vague oracle is a future fix round.
6. **F only:** this review is also F's round-3 check, and it replaces a Codex r3. Were PF5-1..7
   applied correctly in v0.4? Are the 8 findings that were PARTIAL in
   `codex-phase-f-recritique.md` now closed?

## Output format

- **Verdict line:** SOUND, SOUND WITH FIXES, or REWORK.
- **Findings table**, at most 25 rows, most severe first. Columns:
  - **ID:** `O@P@-n`.
  - **Severity:**
    - **BLOCKING:** a wrong build, a broken gate, a money, safety or data-loss path, or a certain
      fix round.
    - **SHOULD**
    - **CUT:** a scope-reduction proposal.
    - **OPERATOR:** needs the operator's decision.
  - **Spec location**
  - **Problem, with evidence:** file:line or section.
  - **Fix:** the **exact replacement text or edit**, so GLM can apply it with no judgment. For CUT
    and OPERATOR, give the options instead.
- Then a short **"Not checked"** list.
- No more than 300 lines in all.

## Inputs and rules

**Docs** live in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:
- the spec;
- `SPEC-v3.md`, `LOCK-ORDER.md`, `phase-A0-spec.md` and `phase-A-spec.md`;
- the A1, A2 and A3 design notes;
- this phase's `codex-phase-@p@-*.md` reviews, its `phase-@p@-*-rulings.md` files, and the Goldfish
  report in `phase-@p@-review/`.

**Code** is at commit `7d580fc` in `/root/AIVORA/drama-box/.scratch/a0d-gateway`. A GLM build is
working in that tree, so read the code with `git -C <that path> show 7d580fc:<path>` or `git grep
7d580fc`, never from the working files.

**Rules:**
- Read by range: grep for headings, then read only the sections you need. Never read a whole design
  note or sweep the code tree. Use code only to confirm an interface.
- **Read-only**, except your findings file. No edits to specs, no tests, no git writes, no `rm`.
- Never print environment variables, keys or tokens.
- **Final message:** the verdict line, the BLOCKING / SHOULD / CUT / OPERATOR counts, and the
  findings path.

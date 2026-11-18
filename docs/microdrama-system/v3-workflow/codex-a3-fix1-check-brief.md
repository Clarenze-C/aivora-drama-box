# Codex check: the A3 fix round 1 (fixes only)

Orchestrator: Opus, 18 Nov 2026. Under the round budget this is the A3 build's last check. It is
scoped to the fixed findings and is **not a fresh full review**. GLM wrote the fixes; Codex wrote
none of them.

## Scope

- Repo: `/root/AIVORA/drama-box/.scratch/a0d-gateway` (branch `feat/a0d-gateway`). Read-only.
- Diff: `86f6e2e..HEAD`, the fix commits only.
- Inputs in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`:
  - `codex-review-a3.md`: your review; the findings are the requirement.
  - `a3-fix1-REPORT.md`: what GLM fixed, its node ids, "pending-ruling", "Flakes" and "Cards".
- **Do not run the integration suite or race tests.** The orchestrator re-runs the gate. Static
  reading, in-memory probes and targeted unit tests only.

## Check

1. **Each BLOCKING finding the report marks fixed:**
   - Is it actually closed?
   - Does its new test fail without the fix and assert the requirement?
   - Did the fix introduce a new defect in the lines it touched?
2. **Each BLOCKING finding not marked fixed** (pending-ruling): one line saying whether GLM's
   recommended ruling is sound.
3. **"Flakes":** is any of them plausibly a real defect rather than load? Say why.
4. **Migration 0035:** if its bytes changed, are 0001–0034 still untouched, and is the change
   sound?

Raise nothing outside these lines. A new problem you notice elsewhere goes under "Cards" as one
line.

## Output

Your final message is saved as
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-check-a3-fix1.md`. It contains:
- verdict **SHIP** (every fixed BLOCKING finding is closed) or **OPEN** (list the ones still open);
- one line per finding: CLOSED / OPEN / REGRESSED, `file:line`, evidence;
- "Cards";
- the validation you performed.

Never print environment variables, keys or tokens.

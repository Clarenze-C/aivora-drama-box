# A2 fix round 1 (GLM): Codex review findings A2R-1..A2R-15 and the 0034 minor

Orchestrator: Opus, 17 Nov 2026. Codex review of `307a81e..825bf0f`:
`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a2.md`. Verdict
FIX-REQUIRED. **Every finding is accepted, including the "Minor" 0034 item.** This is a money path.

Still binding: `a2-build-brief.md` (its test rules and hard limits), `A2-design-note.md` v1.5, and
**`LOCK-ORDER.md` v1.3**. v1.3 changes rank 7b's internal order (A2R-6) and corrects B-4 to
same-identity re-entrancy only (A2R-13).

## Where

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD `825bf0f`.
Commit on top; never amend; never stage the `.venv` symlink. Migrations stay **0032–0034 only**.
Editing 0034's bytes again is allowed (it is unmerged and never applied outside ephemeral test
databases; record this as a deviation, as D-1 did). Never touch 0001–0031.

**Resume:** write `a2-fix1-REPORT.md` first, with a "Resume here", and update it before every
commit. If it exists, resume from it.

## Rulings per finding (the finding text in the review is the requirement; these add the decisions)

| Finding | Ruling |
|---|---|
| A2R-1 | Revalidate the planning snapshot after the whole plan is held. If revisions, allocations or the bucket set changed, restart the transaction and rebuild the plan (bounded restarts; on exhaustion, raise the retryable error). Remove the false comment. |
| A2R-2 | Complete step attribution on **every** posting path: `resolve_billing_recovery`, reconciliation (CPU / disk / GPU without a linked reservation), `rendering/leases.py:624`, and the `rendering/comfy_jobs.py` settlement builders. Linked postings derive the step from the reservation's immutable identity. Unreserved V3 recovery / provider costs require an explicit valid attribution; if none can be derived, refuse loudly rather than post stepless. Lock and mirror the step and envelope in the 7b order. **Restore the A-T10 recovery race to a V3 target.** |
| A2R-3 | A stepless (V1) request keeps its **historical canonical representation**: omit `step_key` from the canonical hash when it is `None`. Add a test: a reservation created with the pre-A2 hash (computed from the committed base example) replays post-A2 without `IdempotencyConflict`. |
| A2R-4 | Provider totals follow `Ledger.apply_receipt` semantics. An adjustment against an ACTIVE reservation is accrued exposure, which a later settlement replaces; an adjustment after settlement is additive. Test Codex's table (400 / +100 / settle 600 → panel accrued 0, settled 600) and an adjustment after settlement. |
| A2R-5 | Validate immutable target ancestry before locking. The locking query is constrained to the owning season. A mismatched target is refused without being locked. |
| A2R-6 | Conform to LOCK-ORDER v1.3 rank 7b: an `ORDER BY` on every multi-row 7b lock query, including inside `md_apply_cap_amendment`; `expire_stale` takes per-season blocks in `season_id` order; the tracer enforces the v1.3 order, not per-account chains. Correct the report's transaction inventory (for example, `release` omits its step locks). Make no V1 "byte-identical" claim; Codex showed V1 billing advisory order and settlement changed. Instead list each V1 lock-sequence change and why it is rank-conformant. |
| A2R-7 | Amendment-aware allowance uses the effective cap. V1 responses stay unchanged. |
| A2R-8 | Under the existing serialization, the total of existing allocations plus new targets must not exceed the source charge. Identical replays are excluded. |
| A2R-9 | Keep the nullable sum. All-unknown means `None`, never 0. Add the all-unknown case. |
| A2R-10 | The production helper requires the approved decision / binding inputs, validates `binding_count`, and checks that the base cap and `CostPolicy` agree. Direct-test conveniences move to test helpers. |
| A2R-11 | Registry entries match the precise ruled path **and** violation shape (`rule`, `target`):<br>• W1: only V1 `begin`'s reservation-SHARE-before-6a shape.<br>• W2: only the exact domain in LOCK-ORDER §5.<br>• Rename the pending entries to `K1b` and `K3`.<br>• K3 must not be shadowed by W1. Prove that with a classification test. |
| A2R-12 | Keep composite identities. Normalize schema-qualified tables. Include successfully acquired non-waiting locks in later LO-1 checks (LO-4). Restore rank 7b's within-family key comparison. Each gap Codex probed becomes a tracer unit test that raises in enforce mode. |
| A2R-13 | Re-entrancy only for the same lock identity. Resolve SQL-function parameters to concrete identities. The LO-C6 body test compares the complete parsed locking sequence of `md_apply_cap_amendment` with the registry declaration. Codex's probe (season A held, amendment for account B) must raise. |
| A2R-14 | Every racing connection sets a bounded `lock_timeout`. Deadlock detection sees translated and retried deadlocks: observe or disable `run_in_transaction` retries for these assertions. Competing ingestion requires both racers to succeed. Add a direct `_verify_invoice` race. Recovery on V3 (with A2R-2). Multi-bucket verification with real, non-zero charge postings. Barriers stay where they are. |
| A2R-15 | Add the missing A-T9 negatives Codex lists (four-level admission matrix, valid multi-step reduction, unapproved exact-value step update, partially applied step amendments, completed step-bound failures, human-authority / V1 amendment negatives). Fix the four weak oracles: use otherwise-valid witnesses, assert the intended rejection, and inspect contested locks while the original transaction is still open. |
| Minor (0034:167) | The deferred guard checks a first amendment's `old_effective` against the base cap, and checks `amendment_revision` against the tip. |

## Rules

- **Tests first.** Every finding gets at least one test that is red on `825bf0f` (use a WIP commit
  on a scratch branch, never a stash). Record the red and green lines and the exact pytest node ids.
- For A2R-14's changed race tests, show each one red with its protected fix reverted on a scratch
  branch, where that is a single-site revert. Where it is not, say why.
- Same test rules and hard limits as `a2-build-brief.md`:
  - real PostgreSQL;
  - offline env vars and `env PATH="/usr/sbin:$PATH"`;
  - `systemd-run --scope -p CPUQuota=45% --quiet`;
  - `--basetemp=/tmp/claude-0/a2-fix1-basetemp`;
  - each command under 10 minutes;
  - `make lint` before every commit;
  - no full `make check`.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens. At the z.ai limit, commit green work and update "Resume here".
- Do not start V1-LOCKFIX (K1, K1b, K2, K3). It has its own brief and runs after this round.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a2-fix1-REPORT.md`, with:
- one row per finding (commit, red and green lines, node ids);
- the corrected transaction inventory;
- the V1 lock-sequence change list;
- the registry entries as they now stand;
- deviations;
- "Resume here".

Top marker when done: `A2 FIX1: ALL DONE`. Final message: one line per finding, then the node-id
list.

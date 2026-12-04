# Review: dramabox-c1

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

- The change to review is `git diff f61ed42717...HEAD` (ai-route passes `--base f61ed42717` and
  appends the diff line; the working directory is the build's worktree, HEAD is d68a61f1b7).
- The contract is the build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c1-build-brief.md — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
                # cap — admission refuses as exhausted, never as a silent pass
                raise BudgetExhausted(
                    "step budget exhausted",
                    account_id=str(acct.id),
                    step_key=request.step_key,
                    step_cap_micro_usd=0,
                    step_committed_micro_usd=0,
                    requested_micro_usd=request.worst_case_micro_usd,
                )
            if step.step_key in PRODUCTION_STEP_KEYS:
                envelope = lock_envelope(tx, acct.season_id)  # the §2.2 mirror
        cats = lock_categories(tx, account_id)
        ledger = self._ledger(
            tx,
            acct,
            cats,
            steps={step.step_key: step} if step is not None else None,
            envelope=envelope,
            parent=parent,
        )
        # An observed overrun stops all new paid work; shutdown/cleanup is exempt from this
        # flag but still bound by the cap check below.
        if acct.blocked and not cleanup:
            raise BudgetExhausted(
                "paid dispatch is blocked by an observed overrun",
                account_id=str(acct.id),
                blocked_reason=acct.blocked_reason,
            )
        if v3 and parent is not None and parent.blocked and not cleanup_exempt:
            raise BudgetExhausted(  # 3.3 truthfulness: a season overrun blocks every child
                "paid dispatch is blocked by a season overrun",
                account_id=str(parent.id),
                blocked_reason=parent.blocked_reason,
            )
        if request.season_id is not None and request.season_id != acct.season_id:
            raise Conflict("reservation season does not match its budget account")
        existing = reservations_matching(tx, request.request_id, request.semantic_key)
        if existing:
            if (
                len(existing) == 1
                and existing[0].account_id == acct.id
                and existing[0].request_hash == request_hash
            ):
                return _as_reservation(existing[0], replayed=True)
            raise IdempotencyConflict(
                "semantic key or request id was reused with different content",
                semantic_key=request.semantic_key,
            )
        if request.expires_at <= ledger.now:
            raise SchemaInvalid("reservation expiry must be in the future")
    
        worst = request.worst_case_micro_usd
        floor = 0 if cleanup else acct.shutdown_reserve
        # 2. step cap — no spill between steps (refuse, never borrow; N2-7):
        if v3 and step is not None and step.committed + worst > step.cap and not cleanup_exempt:
            raise BudgetExhausted(
                "step budget exhausted",
                account_id=str(acct.id),
                step_key=step.step_key,
                step_cap_micro_usd=step.cap,
                step_committed_micro_usd=step.committed,
                requested_micro_usd=worst,
            )
        # 3. child account cap (effective; equals the base cap without amendments):
        if acct.committed + worst + floor > acct.effective_cap and not cleanup_exempt:
>           raise BudgetExhausted(
                "episode allowance exhausted",
                account_id=str(acct.id),
                cap_micro_usd=acct.effective_cap,
                committed_micro_usd=acct.committed,
                requested_micro_usd=worst,
                shutdown_reserve_micro_usd=floor,
            )
E           microdrama.contracts.errors.BudgetExhausted: episode allowance exhausted

src/microdrama/budget/service.py:644: BudgetExhausted
=========================== short test summary info ============================
FAILED tests/integration/v3/test_budget_concurrency.py::test_reserve_races_amendment_raise_between_two_reserves
1 failed, 2311 passed in 7554.43s (2:05:54)
[exit 1]
```

Severity and scope tags (every finding carries both):

- `[BLOCKING]` — shipped code loses work, gives wrong results, or breaks a stated rule of
  the brief. Only these stop the ship.
- `[SHOULD-FIX]` — real, but survivable; it becomes a card, not a round.
- `[NIT]` — style or polish.
- `[prod]` — shipped code. `[test]` — tests and fixtures. A `[BLOCKING][test]` finding does
  NOT block; only `[BLOCKING][prod]` does.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
- [SHOULD-FIX][test] path/to/test_x.py:40 — what is missing
```

or, when nothing blocks and nothing needs a card:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.
One line per finding; cite path and line; say what is wrong and how it fails.

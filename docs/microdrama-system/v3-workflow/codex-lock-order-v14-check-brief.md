# Codex check: LOCK-ORDER v1.4, the 4 applied fixes only (round budget: one check, no fresh review)

Read-only. Target: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md`.
Your critique was `codex-lock-order-v14-critique.md` (NO-GO, 4 findings). GLM accepted all 4 and applied them; the rulings are in
`lock-order-v14-critique-rulings.md`. Code is the fully integrated Phase A tree: worktree
`/root/AIVORA/drama-box/.scratch/v3-integrate2`, commit `9757d42`, package `microdrama/src/microdrama/`. A build may run in that
worktree, so read code with `git show 9757d42:<path>` / `git grep 9757d42`, never from the working files.

## Check only this

For each of your 4 findings: is it **closed** by the draft as it now reads?
1. [BLOCKING] V1 `reference_versions` inversion: the new §5 **K4** entry. Is the cycle described correctly, and is the stated
   fix direction (id-order FOR UPDATE prelocks, strongest mode first) enough to remove it in both `create_lock` and
   `_execute_change`?
2. [BLOCKING] CAST LOCK decide (LO-5): §2 rank 4 now requires member `reference_versions` FOR UPDATE (id order) before the
   `identity_lock_assets` inserts. Is that correct and complete?
3. [SHOULD-FIX] §4 L2 notification family rewrite (attempts → intents; SKIP LOCKED claim). Does it match the code at `9757d42`?
   v3-cards and A6c changed `notifications/sender.py` after `d62705e`.
4. [SHOULD-FIX] `aggregate_sequences` upsert in L2 and the A6b interleaved-emit wording.

Also: does any applied fix introduce a new contradiction with LO-1…LO-6 or with another row? Report only what the fixes caused.

## Output

```
VERDICT: GO | NO-GO
CHECK:
- F1 CLOSED | OPEN | PARTIAL — one line, file:line where relevant
- F2 ...
- F3 ...
- F4 ...
NEW (caused by the fixes only):
- [BLOCKING|SHOULD-FIX|NIT] ...
```

NO-GO only if a BLOCKING is OPEN, or a fix introduced a new BLOCKING.

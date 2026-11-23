LOCK-ORDER v1.4 APPLY: DONE

Accepted 4 / rejected 0 (2 BLOCKING, 2 SHOULD-FIX); none unsettled — every finding was re-verified in the `.scratch/v3-integrate` worktree before ruling.

- BLOCKING 1 → new §5 **K4** (open, no waiver): V1 `reference_versions` inversion deadlock (`identity_lock.py:152-157,222-229` vs `service.py:1527-1546`) confirmed; fix direction = id-order FOR UPDATE prelocks.
- BLOCKING 2 → §2 rank 4 corrected: member `reference_versions` FOR UPDATE **before** `identity_lock_assets` inserts (FK KEY SHARE upgrade, `migrations/0002:272`); C-tail listing reordered; phase-C §10.1(b)/(c) loses per the Authority paragraph.
- SHOULD-FIX 3/4 → §4 L2 row rewritten with the real notification sequences (attempts → intents), `aggregate_sequences` upsert added to L2, A6b "insert-only/leaf-last" wording corrected.

Draft version row now `DRAFT (GLM) + Codex critique applied`; rulings in `lock-order-v14-critique-rulings.md`; `LOCK-ORDER.md` untouched; no code, launches, or commits. K4 is the one open defect for the orchestrator's accept ruling (fix vehicle: V1-LOCKFIX-style round or C1).

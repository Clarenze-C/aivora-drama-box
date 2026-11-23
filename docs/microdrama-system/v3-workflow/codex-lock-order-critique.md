**Verdict: FIX-REQUIRED.**

Read-only review against `307a81e`; the inspected package matches that commit. Static analysis only; no PostgreSQL execution.

**LO-C1 — BLOCKING — W4 permits a concrete V1 deadlock.**  
Evidence: [LOCK-ORDER:90](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:90), [identity_lock.py:116](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/references/identity_lock.py:116), [identity_lock.py:242](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/references/identity_lock.py:242), [story/service.py:746](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/story/service.py:746).

Both transactions qualify for W4:

1. Episode-one Gate 2 approval / `IdentityLocks.create_lock` holds episode 1 and season S.
2. `StoryService._claim_episode(episode_2)` holds episode 2, then waits for S.
3. Identity-lock creation reaches its sibling-episode scan and waits for episode 2.

The cycle is `S → episode_2 → S`. Story claiming checks the missing identity lock **after** its season acquisition, so eventual refusal cannot prevent this deadlock. Disjointness from V3 does not establish safety among V1 transactions.

**Replacement:** Remove this W4 exemption. Resolve immutable season identity first, then acquire the season row before episode rows in both paths, including the review caller’s initial episode lock. Add the episode-one approval versus episode-two claim race.

**LO-C2 — SHOULD-FIX — L28/L29 acquirers can hold the wrong season guard; the tracer accepts that silently.**  
Evidence: [LOCK-ORDER:61](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:61), [LOCK-ORDER:127](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:127), [v3_gates.py:249](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_gates.py:249), [v3_tracks.py:210](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_tracks.py:210).

`lock_scope_track` locks the command’s season, then the independently supplied episode/extension. Ancestry validation occurs later in `resolve_binding`. `_lock_extension` likewise locks the extension **before** checking its season; `open_gate` also accepts an independently supplied episode. A mismatched scope therefore acquires L28/L29 without its actual season’s L27 guard. Checking only “the guard family is held” silently accepts this violation.

**Replacement:** Prove immutable ancestry before acquiring the child lock, and constrain the locking query to that ancestry. Require the tracer to verify the **specific guard identity**, including episode-to-season resolution.

**LO-C3 — SHOULD-FIX — `_verify_invoice` acquires L22 without L10.**  
Evidence: [LOCK-ORDER:63](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:63), [billing.py:412](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/billing.py:412).

This method opens its own transaction and immediately locks the bucket observation at line 414. It acquires no 451046 advisory. Contrary to §3’s explanation, this acquisition is a separate method from `verify_invoice_period`’s inner revision path; the latter’s proposed plan does not protect it. The existing reconciliation unit test invokes this method.

**Replacement:** Include `_verify_invoice` explicitly in A2’s fixes: pre-acquire its bucket-identity advisory and, for MATCHED finalization, its 451048 key before the bucket row. Alternatively, remove the obsolete method and migrate its caller.

**LO-C4 — SHOULD-FIX — W2’s proof and §6’s “no path locks both” premise contradict the pinned code.**  
Evidence: [LOCK-ORDER:88](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:88), [LOCK-ORDER:109](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:109), [benchmark_service.py:423](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/pipeline/benchmark_service.py:423), [billing.py:812](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/billing.py:812).

`_lock_gate_rows` locks **leases → reservations → provider operations**. Its callers already hold account/category locks. W2 describes only the podless-resolution variant and omits these additional inversions and acquisitions after benchmark “leaves.” Furthermore, the canonical wrapper already locks account/categories **before** 451051 and the lease; W2 gives its order incorrectly. Testing that this wrapper has no callers cannot establish the claimed safety.

**Replacement:** Replace W2 with an exhaustive, call-site-scoped benchmark exception recording the complete legacy order and checking its actual competing paths. Explicitly resolve its lease-before-operation suffix against rank 6c. Remove §6’s “changes no code” assertion.

**LO-C5 — SHOULD-FIX — Publishing rows are not leaves in existing outcome transactions.**  
Evidence: [LOCK-ORDER:71](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:71), [LOCK-ORDER:80](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:80), [publishing/service.py:775](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/publishing/service.py:775), [publishing/service.py:896](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/publishing/service.py:896).

Submit and poll outcome transactions hold `platform_posts`, then acquire the episode `FOR UPDATE` through `_mark_publishing` / `_maybe_complete_episode`. Thus L33 is followed by a ranked waiting acquisition. No listed waiver or A2 fix covers this.

**Replacement:** Record these outcome transactions as fixes: resolve the post’s immutable episode identity, acquire rank-4 episode first, then the post. Retain leaf status only for transactions whose actual suffix satisfies it.

**LO-C6 — SHOULD-FIX — The tracer cannot observe the proposed amendment function’s lock order.**  
Evidence: [LOCK-ORDER:117](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER.md:117), [A2:425](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/A2-design-note.md:425), [A2:437](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/A2-design-note.md:437).

`md_apply_cap_amendment` acquires mutex, parent, account, step and category locks inside PostgreSQL. A transaction-object wrapper sees the function invocation, not those statements. A caller holding a child account before invoking the function silently passes the specified tracer, yet can deadlock against an amendment holding the mutex and waiting for that child.

**Replacement:** Explicitly cover SQL-function bodies with test-database lock instrumentation or dedicated concurrent order checks, including this caller-held-child inversion. Do not count invocation-only tracing as enforcement of their internal acquisitions.

N2R4-1 and N2R4-2 are **closed at specification level** by §6. N2R4-3’s required ordering is adopted, but its implementation-impact claim needs LO-C4’s correction. W1 and W3 have no additional demonstrated cycle in the audited paths. L21 and both L23 acquisitions take their stated guards.
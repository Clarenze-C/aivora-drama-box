**Verdict: FIX-REQUIRED — six BLOCKING production findings.**

Reviewed `7d580fc..86f6e2e`; HEAD is `86f6e2e`. There are no tracked changes in `git diff HEAD`. The probe stub was excluded.

I could not write `codex-review-a3.md` because this session’s filesystem permissions are read-only. The report follows.

Paths below use `S/` for `microdrama/src/microdrama/` and `X/` for `microdrama/tests/`.

**Findings**

**A3R-1 — BLOCKING — A season’s own amendment mark can leave its fence unchanged.**  
[S/core/v3_tracks.py:1756](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_tracks.py:1756)

`own_bump` compares the marked scope ID with `row["id"]`, which is the track-row UUID. A season mark carries `season_id`. When those UUIDs differ, the mark misses `own_bump`, then reaches the `scope_kind == "season": continue` at line 1798. The rewind commits without a content bump or sweep. Old jobs consequently still pass the fence and can apply invalidated content.

The in-memory probe returned `bumped=False`, zero content updates and zero sweeps for an explicit own-season mark. An own-episode mark instead takes the “other mark” path, increments display revision twice and reports incorrect fence metadata.

**Fix:** compare marks with the natural scope identity—`season_id`, `episode_id` or `extension_id`—and use that identity consistently when excluding the own mark. Advance each changed scope’s display revision exactly once.

**A3R-2 — BLOCKING — Worker-name loss does not fence handler writes.**  
[S/workers/runtime.py:313](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/workers/runtime.py:313), `S/core/jobs.py:996`

Ownership checks surround runtime claims, finish and defer. They do not reach handler-facing `lease_guard` or `heartbeat`. After its dedicated connection dies, the old process’s own unexpired job still has `lease_owner=name#old-token`; `_holds_lease` therefore continues accepting it.

The probe lost the name inside a handler, passed the real `JobService.lease_guard`, and reached the write callback. Runtime ownership checking refused completion only afterwards.

**Fix:** propagate the ownership validator into every handler-facing guarded mutation and heartbeat. Check it before the write, retain the incarnation comparison under the job lock, and stop immediately on ownership loss.

**A3R-3 — BLOCKING — Cancelled paid recovery cannot retry after result commit.**  
[S/core/jobs.py:1451](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/jobs.py:1451), `S/core/v3_recovery.py:194`

`settle_cancelled_operations` always calls `record_result`. If its transaction commits SUCCEEDED and the process dies before `paid_settler`, rediscovery finds the active reservation, but the next pass attempts SUCCEEDED→SUCCEEDED. That transition is forbidden, so execution never reaches the money callback.

The probe raised `InvalidTransition: provider operation SUCCEEDED -> SUCCEEDED is not allowed`.

**Fix:** lock and validate the linked operation, recognize an already-recorded terminal result, and repair incomplete evidence/aftermath without repeating its transition. Re-run idempotent money settlement after commit until its durable completion predicate succeeds. Do not widen terminal transitions.

**A3R-4 — BLOCKING — Stale paid reconciliation has no working settlement dispatch and can disappear before accounting.**  
[S/core/v3_recovery.py:183](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_recovery.py:183), `S/core/jobs.py:1310`

The paid dispatcher accepts only CANCELLED candidates. Stale NEEDS_RECONCILIATION paid operations are discovered, then skipped without probing or settling. The probe returned `skipped:NEEDS_RECONCILIATION:SUBMITTED`, with zero probe and settlement calls.

Separately, `resolve_reconciliation(SUCCEEDED)` can quarantine a recorded success and close the job while its reservation remains ACTIVE. It performs no money settlement or settlement-completion check. Discovery then excludes the SUCCEEDED job, losing the automatic accounting path.

**Fix:** provide the observation-only paid arm for stale/cancelled-scope NEEDS_RECONCILIATION jobs. Keep incomplete accounting durably discoverable. Complete idempotent settlement before closing reconciliation, or retain a durable aftermath item that survives that closure. Keep money posting outside the operation-lock transaction to preserve LO-2.

**A3R-5 — BLOCKING — The completion predicate can forget a paid failure with unsettled money.**  
[S/core/v3_recovery.py:63](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_recovery.py:63)

Settlement is considered incomplete only when `submitted_at` is present. A legal PENDING_SUBMIT→FAILED result does not set that timestamp: `_SUBMISSION_STATES` excludes FAILED. This includes a lost submit acknowledgement followed by authoritative failure evidence carrying usage.

After the cancelled settlement transaction writes its annotation, a crash before accounting leaves an ACTIVE reservation but no evidence or aftermath flag keeping the operation discoverable. The probe returned zero candidates for that state.

**Fix:** derive required accounting from the reservation and persisted execution/usage evidence, independently of `submitted_at`. Include paid failures and cancellation outcomes that incurred cost, and preserve their recovery item until accounting completes.

**A3R-6 — BLOCKING — D-7 applies an admission refusal to paid observation.**  
[S/workers/runtime.py:281](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/workers/runtime.py:281)

The forecast gate runs before every handler, including a claimed WAITING_EXTERNAL poll. If the forecast now exceeds the cap, runtime calls `defer`; `_apply_defer` sees the existing SUBMITTED operation and moves the job to NEEDS_RECONCILIATION. Its polling/settlement handler never runs. The paid recovery pass then skips that population, as in A3R-4.

The probe produced `BUDGET_DEFERRED`, one quarantine call and zero polling-handler calls for existing paid work.

**Fix:** evaluate the live forecast gate at actual begin/rearm/new-submit admission boundaries. Polling, terminal collection and settlement must remain available regardless of a new-admission budget refusal.

**A3R-7 — SHOULD-FIX — Collector replay assumes quarantine already exists.**  
`S/core/v3_collect.py:167`

Equal operation state suppresses all evidence repair. A terminal result committed before aftermath therefore cannot gain missing quarantine evidence through replay. The probe classified such a result stale but called `record_stale` zero times. Also, job-only cancellation with an unchanged scope is classified current; lease-free collection then records neither installation nor quarantine.

**Fix:** determine installation authority from both scope and locked job/recovery state. Idempotently ensure required evidence on terminal replay; do not infer its existence solely from operation state.

**A3R-8 — SHOULD-FIX — LLM recovery does not complete its advertised aftermath.**  
`S/llm/cancel_outbox.py:290`, `:434`, `:524`; `S/core/v3_recovery.py:71`

AD-11 settlement and V3 evidence append occur in separate transactions, while the adopter excludes terminal operations on its next scan. `settle_llm_under_recovery` repeats terminal transitions on DONE replay. Its aftermath helper handles CANCELLED only, despite promising stale reconciliation resolution; discovery can then forget the terminal stale job once evidence exists. The added UNKNOWN scan also reaches terminal gateway answers whose direct transitions are illegal.

**Fix:** make terminal recovery repairable without re-transitioning, complete the separately defined stale reconciliation aftermath, and route authoritative UNKNOWN answers through legal evidence-backed transitions. Connect independent rediscovery to an actual recovery driver.

**A3R-9 — SHOULD-FIX — A season mark sweeps unmarked child scopes.**  
`S/core/v3_tracks.py:1805`, `:1569`

A season mark schedules `(None, None)`. `_sweep_cancellable` interprets those values as wildcards, cancelling episode and extension jobs even when their fences were not marked. That contradicts §3.3 and the report’s “exactly the content-bumped scopes” claim.

**Fix:** distinguish whole-season cancellation from exact season-scope invalidation. For a season-only amendment mark, restrict the sweep to jobs with both child-scope columns NULL.

**A3R-10 — SHOULD-FIX — Completion/defer cancellation races escape as raw conflicts.**  
`S/workers/runtime.py:350`, `:370`, `:378`

Cancellation between handler return and completion makes ordinary `finish`/`defer` raise `Conflict` outside the handler exception block. The same issue affects admission cancellation if the sweep has already revoked the lease. Database guards prevent the forbidden write, but runtime does not implement the specified stop-without-finish outcome.

**Fix:** handle verified lease loss at each completion/defer boundary and return the existing stop outcome without attempting another finish.

**A3R-11 — SHOULD-FIX — Migration 0035 still has a SQL-NULL escape for a non-object input.**  
`microdrama/migrations/0035_v3_fence_quarantine.sql:18`

For `input='["expected_content_revision"]'::jsonb`, `?` is true, but the keyed extraction returns SQL NULL. The remaining conjunction evaluates NULL, which passes a CHECK. No existing jobs constraint requires an object.

**Fix:** require `jsonb_typeof(input) = 'object'` and make the complete V3 predicate explicitly false on NULL. Use a follow-up migration if 0035 has already been applied.

**A3R-12 — SHOULD-FIX — A-T18 can pass after a duplicate submit call.**  
`S/testing/worker_children.py:155`, `X/integration/v3/test_paid_unit_recovery.py:471`

The fake deduplicates before journalling another submit. Two `submit` calls produced one `gen.submitted` event in the probe. Thus boundary 2 can miss a regression that blindly calls submit again.

The UNKNOWN “rerun” is also vacuous: RESUME leaves the job RUNNING under a bare identity, while the replacement child claims under an incarnation identity and can exit idle without executing it. No-lease-revival assertions are incomplete for the NEEDS_RECONCILIATION boundaries.

**Fix:** journal every submit invocation before provider deduplication, assert actual replacement execution, and check cleared leases plus rejection of the old identity at all four boundaries.

**A3R-13 — SHOULD-FIX — A-T8/A-T12a omit required V3 coverage.**  
`X/integration/v3/test_runtime_lanes.py:324`, `X/integration/v3/test_fence.py:1055`

The A0 signals are genuinely raised, but their jobs are unscoped V1 jobs. The incarnation test exercises finish after a sleeping handler, not guarded writes inside it. A3’s tests never instantiate `LlmStep` with the admission callable, do not cover its required admission/recovery state matrix, and do not drive recovery discovery through completion after the simulated crash. Several scope-specific rewind edges also remain untested.

**Fix:** add the specified V3 matrix and aftermath assertions. Keep these test-oracle additions as cards under the round budget.

**A3R-14 — SHOULD-FIX — The seven competing tests provide less proof than reported.**  
`X/integration/v3/test_lock_order.py:1683`

Real connections and bounded lock timeouts are present. However, many opponents are synchronized only by `sleep(0.3)`; tests do not establish that the opponent reached its conflicting lock before releasing the holder. T4 lacks the worker-first order and does not exercise runtime translation. T2 substitutes Python callbacks for persisted content/closure effects. T7b tests operation-state transitions, not charges or canonical receipt settlement.

**Fix:** synchronize both contenders at the specified boundaries, assert thread completion, persist the canonical effects, and use real idempotent accounting for the money assertions. Retain the justified unconstructable-order exception.

**A3R-15 — SHOULD-FIX — Existing W1 accidentally covers the new V3 functions.**  
`X/lock_tracer.py:879`, `:942`

Registry matching uses substrings. `provider_ops.begin` matches `provider_ops.begin_v3`, and `provider_ops.resubmit` matches `provider_ops.resubmit_allowed_v3`. Both V3 caller probes classified a reservation-SHARE→6a inversion as W1. The current implementations use the correct order, but the tracer would waive that regression.

**Fix:** match exact qualified function names or explicitly exclude the V3 variants; assert that both V3 inversion probes remain unclassified.

**Minor**

- SHOULD-FIX — `S/core/jobs.py:1451`: validate each result’s operation belongs to the supplied job and acquire multiple operation locks in ID order.
- SHOULD-FIX — `S/core/v3_collect.py:146` and `S/llm/cancel_outbox.py:425`: recovery bypasses need an explicit audited authority and validated job/operation/invocation linkage.
- SHOULD-FIX — `S/core/v3_recovery.py:195`: reconstruct artifact and receipt references; the pass currently creates immutable success evidence with empty references.
- SHOULD-FIX — `S/core/v3_tracks.py:1583`: recheck cancellability under the job lock; a concurrent ordinary finish can otherwise abort the entire cancellation transaction.
- SHOULD-FIX — `S/core/v3_tracks.py:1398`: season cancellation changes child tracks without advancing their display revisions and emits the season revision for those children.
- SHOULD-FIX — `S/workers/runtime.py:281`: the optional forecast gate precedes workflow refusal, so an undeclared V3 job can receive budget deferral instead of WORKFLOW_MISMATCH.
- SHOULD-FIX — `X/integration/persistence/test_migrations.py:1212`: A-T16 compares jobs only, despite claiming preservation of every existing row.

**§3.2 call-site classification**

| Call site | Classification | Assessment |
|---|---|---|
| `S/core/jobs.py:604` — enqueue fence | Admission | Correct placement before INSERT. |
| `S/core/jobs.py:767,780` — claim prechecks | Admission | Correctly unlocked; in-flight quarantine precedes them. |
| `JobService.claim` — WAITING_EXTERNAL | Observation leasing | Correctly permits polling; downstream D-7 breaks the split, A3R-6. |
| `S/core/v3_tracks.py:429` — `job_admission` | Admission | Correct helper; no current production caller wires it into V3 LLM execution. |
| `S/llm/step.py:834,855` — begin/rearm seam | Admission | Ordered before lease guard. Required V3 branch coverage is absent. |
| `S/llm/step.py:762` — existing-operation dispatch through `ensure` | Mixed | Still enters the throwing admission seam before polling/terminal dispatch; correct prior recovery routing is essential and incomplete. |
| `S/llm/step.py:731` — `settle_under_recovery` | Observation/settlement | No begin/rearm/submit; aftermath defects in A3R-8. |
| `S/core/v3_collect.py:82` — paid submit admission | Admission | Fence then lease guard in caller’s transaction. |
| `provider_ops.begin_v3` / `resubmit_allowed_v3` | Admission primitives | Correct 6a→6c→7b order and atomic eligibility validation; caller supplies fence/lease prefix. |
| `S/core/v3_collect.py:134,181` — collector | Observation/settlement; conditional installation | Uses classification, not throwing fence. Recovery/evidence defects in A3R-7. |
| `S/core/jobs.py:1237,1326` — reconciliation adoption | Observation/settlement | Correct classify-before-job order and stale RESUME refusal; accounting completion missing, A3R-4. |
| `S/core/jobs.py:1440,1463` — cancelled paid settlement | Observation/settlement | Correct classification and stays-CANCELLED intent; terminal retry fails, A3R-3. |
| `S/llm/reconciler.py:194,195,201` | Recovery routing | Plain classification reads, then settlement entry; terminal aftermath discovery remains incomplete. |
| `S/llm/cancel_outbox.py:290,350` — AD-11 adoption/evidence | Observation/settlement | Evidence is a separate transaction; terminal rediscovery gap. |
| `S/llm/cancel_outbox.py:423,548` — recovery body | Observation/settlement | Correct ordered classification; terminal replay/aftermath incomplete. |
| `S/core/v3_recovery.py:158,180,195` — dispatcher | Observation/settlement | Paid stale reconciliation skipped; predicates incomplete. |
| `S/workers/runtime.py:281` — forecast gate | Admission gate | Misapplied to observation/settlement, A3R-6. |
| Amendment/cancel sweeps | Revocation | Correct cancellable enumeration; own-mark and scope-selection defects above. |
| Test child `S/testing/worker_children.py:408,478` | Admission, then collection | Exercises the paid seams; provider oracle hides repeated submit calls. |

Every continuation enqueue goes through the central admission seam. The normative callers are:

| Call sites | Classification |
|---|---|
| `S/rendering/routing.py:725,944` | Admission |
| `S/review/service.py:471,1294,1348` | Admission |
| `S/review/intake.py:741,854` | Admission |
| `S/qa/repairs.py:1263,1308,1444` | Admission |
| `S/core/api.py:119` | Admission |
| `S/pipeline/runner.py:187` | Admission |
| `S/scheduling/service.py:153` | Admission |
| Additional callers `S/pipeline/canary.py:784`, `S/pipeline/experimental_world.py:263` | Admission through the same seam |

**Fence, cancellation and lock inventory**

Scope resolution consistently selects extension, then episode, then season. The locked child lookups constrain ancestry. Episode revision comparison remains independent of the season revision. `closed_at` is correctly used for extension cancellation. Ordinary future fences raise `Conflict`.

The stale-artifact inequality/equality CHECKs implement N3-4. All 34 migration files numbered 0001–0034 are byte-identical to the base.

| Report transaction | Static lock-order assessment |
|---|---|
| V3 enqueue | 2a SHARE → guarded 2b/3 SHARE → job INSERT. Correct. |
| Claim admission | 5 SKIP LOCKED → unlocked scope reads. Correct. |
| LLM begin/rearm | 2a/child admission prefix → 5 SHARE → 6a → operation write. Correct when injected. |
| V3 paid begin | Fence/lease prefix → 6a → 6c INSERT → 7b reservation validation. Correct. |
| V3 paid rearm | Caller prefix → 6a → 6c UPDATE → 7b validation. Correct. |
| Collector | 2a/child SHARE → 5 SHARE or UPDATE → 6c → evidence inserts; money after commit. Correct rank sequence. |
| Reconciliation | 2a/child SHARE → 5 UPDATE → evidence/status. Correct. |
| Admission cancellation | 5 UPDATE only. Correct. |
| `cancel_in` | 5 UPDATE → invocation forwarding/status/events. No track acquisition afterwards. |
| Cancelled paid settlement | 2a/child SHARE → 5 UPDATE → 6c → evidence; money after commit. Multiple results need ID ordering. |
| LLM recovery | 2a/child SHARE → 5 UPDATE → 6c → mirrors/evidence. Correct rank sequence. |
| AD-11 adopter | 6c → mirror/event writes; separate evidence transaction. No new ranked inversion found. |
| `cancel_season` | 1 → 2a → guarded child updates → ordered jobs. Correct ranks. |
| `cancel_episode` | 1 → 2a → ancestry-constrained 3 → ordered jobs. Correct. |
| Rewind mark loop | 2a remains held; 2b/3 updates are guarded by that season; then jobs. LO-3 permits the child order. Scope/bump semantics are defective. |
| Worker name ownership | Rank-0 session lock on a dedicated autocommit connection. Correct isolation; handler enforcement incomplete. |
| D-7 forecast reads | Separate read-only transaction; no ranked lock acquisition. Permission classification is defective. |
| Test provider journal | Independent test-only event transactions. |

No additional concrete lock cycle was demonstrated by static inspection.

The V1 lock-sequence claim is supported: `record_result`, `resubmit_allowed` and `lock_linked` have identical ASTs; `begin` changes only the factored reservation-presence guard. Remaining V1 paths retain their prior lock chains or bypass the V3 branches.

**Acceptance-test assessment**

| Requirement | Assessment |
|---|---|
| A-T8 | Real subprocesses cover queue isolation, duplicate names, replacement, connection termination, janitor and graceful SIGTERM. Real A0 signals are raised, but on V1 jobs. Handler-internal ownership fencing is not tested. |
| A-T12a | Scope checks and basic collection/admission paths are exercised. The required LLM admission/recovery matrix, complete automatic aftermath recovery and all scope-specific edges are absent. “Money normal” frequently means a callback-list assertion. |
| A-T16, A3 | Populated upgrade and stated object-payload rejection cases are present; stale-artifact CHECK/append-only assertions are meaningful. Preservation comparison covers jobs, and the non-object NULL escape is missing. |
| A-T18 | Real deaths exist at all four boundaries, including parent SIGKILL; accepted-submit evidence is durable. Duplicate call detection, UNKNOWN rerun execution and boundary-wide lease assertions are insufficient. |
| §7.1 enqueue/amendment | Both orders represented; opponent lock arrival is not proven. |
| §7.2 collector/amendment | Both orders represented; persisted intermediate content and closure visibility are not established. |
| §7.3 reconciliation/amendment | Both orders represented; assertions establish quarantine/status rather than paid accounting. |
| §7.4 cancellation/worker | Cancellation-first only; raw guard/finish refusal does not prove runtime translation. |
| §7.5 claim/amendment/cancel | Admission-first uses a real held amendment transaction; committed-first cases are sequential. Both semantics are checked. |
| §7.6 begin/rearm competitors | Real contention and one-writer assertions exist; no proof that each opponent reached its lock before holder release. |
| §7.7 release/settlement | Release cases cover begin/rearm in both orders. Settlement cases prove operation transitions, not exactly-once receipt accounting. |

The pooled tests set `lock_timeout=15000ms`; raw holders use `10s`; transaction retries are disabled. Those are useful bounds, but sleeps do not replace the required contender barriers.

**Report deviations**

| Deviation | Ruling |
|---|---|
| P6 `WorkerDeployment.v3_job_types` | **Agree** with explicit declaration and default-off composition. Current non-test composition declares none. Any Python caller can declare types through the public constructor/runtime API today; it is not test-restricted. The universal WORKFLOW_MISMATCH claim has the forecast-gate ordering exception noted above. |
| P6 A-T18 PENDING_SUBMIT route and RESUME recovery | **Agree** with those legal recovery choices; **object** to the claimed complete no-revival/exactly-one-submit proof, A3R-12. |
| P4 FK KEY-SHARE park point | **Agree.** The operation INSERT pins the referenced reservation, preventing release from winning at the later proposed park point. |
| P4 settle-then-rearm race unconstructable | **Agree.** Rearm requires NOT_FOUND, whose outgoing settlement set is empty. The sequential terminal refusal is appropriate; it does not establish money-settlement concurrency. |
| P4 real budget scaffold | **Agree.** Counter-consistent service-created reservations are necessary. |
| P2 missing captured red evidence | **Agree** with disclosing the evidence gap rather than reconstructing it. |
| P3 sweep only content-bumped scopes | **Agree** with the §6.1 interpretation; **object** to the implementation, A3R-1/A3R-9. |
| P3 return/event fence values follow marks | **Agree** with the intended semantics; own-season/episode marks currently violate them, A3R-1. |
| P1 future fence → Conflict | **Agree.** Corruption is not stale work. |
| P1 extension `closed_at` and integer-trigger interaction | **Agree.** Both match the existing schema and guard model. |

**Tracer registry and D-7**

A3 added or changed **no registry entries**. `lock_tracer.py`, its autouse fixture and the Makefile are byte-identical to the base. Default mode remains enforce. W1 and W2 remain registered; K1/K1b/K2/K3 remain absent. A3 nevertheless broadens W1’s effective matches through its new function names, A3R-15.

D-7 is evaluated through a fresh read-only transaction on every invocation and is not cached. Current production composition registers neither the gate nor V3 types. Its unconditional placement incorrectly gates existing money observation, A3R-6.

**Validation performed**

- Static review against all three binding inputs and the committed A3 range.
- Byte comparison of migrations 0001–0034 and tracer/configuration files.
- AST comparison of the V1 provider-operation paths.
- In-memory reproductions of the fence omission, ownership gap, terminal retry failure, recovery omissions, collector evidence gap, duplicate-submit oracle and D-7 polling refusal.
- Two in-memory classifications confirming accidental W1 coverage of V3 functions.
- Targeted tracer and V3 contract tests: **31 passed in 12.84s**; generated-contract drift check passed.
- No integration suite or race test was run. The orchestrator’s full-gate results were not used as verified evidence.
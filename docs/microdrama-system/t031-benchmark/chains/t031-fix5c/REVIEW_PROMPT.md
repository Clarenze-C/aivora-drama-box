# Check of fixes: dramabox-t031-fix5c

A scoped fix round ran on a money path (RunPod billing and termination) for the five findings below. They are the ones
Codex's check of chain `dramabox-t031-fix5b` left open (`chains/t031-fix5b/CHECK.md`). This is NOT a fresh review.
Check ONLY whether each listed finding is resolved by the fix diff `215a3fefb8...44b6f4bc52`. The diff is read-only, and the
working directory is the build's worktree. The fix brief is `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5c-build-brief.md`. It states what "fixed" means for each finding.

**The Opus ruling in the brief replaces fix5b's scope wording; check F1 against it.**
- The scoped pass must never change the lifecycle or termination state of a lease outside `lease_ids`.
- It must never terminate a pod that is not bound to a lease in `lease_ids`.
- It MAY read a bound pod's whole lease chain and write that bucket's allocations through `derive_allocations()`,
  provided that re-ingesting the bucket never double-counts.
- So F1 is resolved when those conditions hold and are tested. Reading the chain alone is not a finding.

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:743 — The scoped pass still reads leases outside `lease_ids` during billing. When it ingests a new bucket for a warm-transferred pod, `BillingRepository.derive_allocations()` selects the entire lease chain by pod ID, including the other experiment’s lease.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:744 — If the RunPod list call fails, the billing deferral is bypassed because `_present_owned_pod_ids` is `None`. A successful direct pod lookup can then let billing ingest for an `ACTIVE` lease in `RELEASING` before the cleanup loop retries termination.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1911 — The new fallback always uses the oldest contradicted acquisition’s credentials and namespace, even after its cleanup finishes. If a later contradicted acquisition used a different namespace or account, every scoped sweep misses its pod and the terminal cleanup branch leaves it accruing charges.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:1063 — The new scoped absence check compares current lease bindings against an earlier provider scan. If the independent janitor attaches a late pod after that scan, the scoped pass can mark the still-running pod terminated and close its storage interval. Later recovery skips the pod because termination is already recorded.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:907 — The new recovery path for `RELEASING` leases records the sweep start as the verified termination time. If deletion crosses an hourly billing boundary, the stored window excludes the final hour of charges, and the later shutdown preserves that earlier timestamp.
```

Verify evidence from the fix round (tail of the verify log):

```
tests/contract/rendering/test_routing_contract.py ....                   [ 85%]
tests/contract/research/test_research_contract.py .........              [ 87%]
tests/contract/review/test_review_contract.py .............              [ 89%]
tests/contract/scaffold/test_package_boundaries.py ..................    [ 93%]
tests/contract/story/test_story_contract.py ........................     [ 98%]
tests/contract/workers/test_workers_contract.py .....                    [100%]

======================= 462 passed in 251.58s (0:04:11) ========================
.venv/bin/python -m pytest tests/integration
============================= test session starts ==============================
platform linux -- Python 3.13.11, pytest-9.1.1, pluggy-1.7.0
rootdir: /root/AIVORA/drama-box/.scratch/t031-fix4/microdrama
configfile: pyproject.toml
plugins: timeout-2.4.0, anyio-4.15.1
timeout: 300.0s
timeout method: signal
timeout func_only: False
collected 279 items

tests/integration/persistence/test_billing_repository.py .               [  0%]
tests/integration/persistence/test_billing_schema.py .                   [  0%]
tests/integration/persistence/test_constraints.py ...................... [  8%]
........................................................................ [ 34%]
.....                                                                    [ 36%]
tests/integration/persistence/test_ephemeral_pg_guard.py ....            [ 37%]
tests/integration/persistence/test_migrations.py .........               [ 40%]
tests/integration/persistence/test_object_store_and_assets.py .......... [ 44%]
.....                                                                    [ 46%]
tests/integration/persistence/test_schema_catalog.py ....                [ 47%]
tests/integration/persistence/test_season_owner_migration.py ....        [ 49%]
tests/integration/persistence/test_t045_finality_migration.py ........   [ 51%]
tests/integration/pipeline/test_full_mock_path.py .                      [ 52%]
tests/integration/pipeline/test_repair_media_chain.py ....               [ 53%]
tests/integration/pipeline/test_scheduler_driven_path.py ..              [ 54%]
tests/integration/pipeline/test_t045_canary_composed.py ................ [ 60%]
............................                                             [ 70%]
tests/integration/pipeline/test_t045_canary_db_durable.py ..             [ 70%]
tests/integration/scaffold/test_isolated_services.py ...                 [ 72%]
tests/integration/script_maker/test_composed_script_maker_path.py ..     [ 72%]
tests/integration/script_maker/test_owner_intake_path.py ......          [ 74%]
tests/integration/validation/test_at01_budget_concurrency.py ....        [ 76%]
tests/integration/validation/test_at02_approval_provenance.py ....       [ 77%]
tests/integration/validation/test_at03_identity_lock.py ...              [ 78%]
tests/integration/validation/test_at04_crash_recovery.py ....            [ 80%]
tests/integration/validation/test_at05_at06_at07_media_qa.py ........... [ 84%]
.                                                                        [ 84%]
tests/integration/validation/test_at08_flood_isolation.py ...            [ 85%]
tests/integration/validation/test_at09_publish_faults.py ......          [ 87%]
tests/integration/validation/test_at10_at11_at12_hooks_membership_qualification.py . [ 88%]
...                                                                      [ 89%]
tests/integration/validation/test_at13_security_offline_wall.py ....     [ 90%]
tests/integration/validation/test_t042b_continuity_qa.py ..............  [ 95%]
tests/integration/validation/test_t044b_gate2_owner_metadata.py .        [ 96%]
tests/integration/validation/test_t047_v2_composed_acceptance.py ....... [ 98%]
....                                                                     [100%]

======================= 279 passed in 2043.70s (0:34:03) =======================
make check: all offline checks passed
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make pilot
.venv/bin/python -m microdrama.pipeline.demo
[mock] microdrama offline pilot demo — OFFLINE_MOCK, all providers fake
[mock] W01   research               OK       (auto)
[mock] GATE1 season_approval        APPROVED (HUMAN)
[mock] W02   compile_season         OK       (auto)
[mock] W03   write_episode          OK       (auto)
[mock] W04   prepare_references     OK       (auto)
[mock] W05   render_shots           OK       (auto)
[mock] W06   assemble_and_variants  OK       (auto)
[mock] W07   qa                     GREEN_WITH_UNKNOWNS (auto)
[mock] W08   gate2_approval         APPROVED (HUMAN)
[mock] W09   publish                OK       (auto)
[mock] W10   community_and_membership OK       (auto)
[mock] W11   analytics              OK       (auto)
[mock] W12   janitors               OK       (auto)
[mock] media exported: 16 file(s) -> out/pilot-demo/media
[mock] report: out/pilot-demo/run-report.json
[mock] settled micro-usd: 303000 (fake providers; no real money)
[exit 0]
```

Report a finding ONLY if:

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags:
- `[BLOCKING]` = shipped code loses work, gives wrong results, leaves a paid resource running or mis-billed, or breaks a
  stated rule of the brief;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = style;
- `[prod]` = shipped code;
- `[test]` = tests and fixtures.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
```

or:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.

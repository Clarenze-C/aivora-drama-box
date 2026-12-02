# Review: dramabox-t031-fix6 (scoped, money path)

A scoped GLM build ran on the T031 RunPod billing and termination path. The brief is `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-build-brief.md`. It states three items,
F1–F3, and what "done" means for each. The diff is `44b6f4bc52...384b69c747`; it is read-only, and the working directory is
the build's worktree.

This is NOT a fresh review of the whole benchmark. Review ONLY:

1. Whether each of F1, F2 and F3 is done as the brief defines it, with its tests. The tests must be red on the base and
   green on the head.
2. Whether the diff itself introduces a defect on the money path:
   - a pod left running or terminated wrongly;
   - billing double-counted or dropped;
   - a hold released while spend is unverified;
   - another experiment's lifecycle state changed;
   - a refusal or audit weakened.

Specific traps to check:

- **F1** must not make a SUBMITTED operation resolvable while its source pod is still bound or live, nor when its
  termination is unverified.
- **F2**
  - must never ingest a bucket twice across re-ingest, the scoped pass and the full sweep;
  - must not rewrite `terminate_verified_at`;
  - must not ingest buckets of a different pod or account.
- **F3** must not change the behaviour of sweeps driven with a caller's world: resume's owed cleanup, reconcile's fenced
  recovery and `_finish_phase`. An idle or expired coordinator lease must still be cleaned up.

Verify evidence from the build (tail of the verify log):

```
tests/contract/rendering/test_routing_contract.py ....                   [ 85%]
tests/contract/research/test_research_contract.py .........              [ 87%]
tests/contract/review/test_review_contract.py .............              [ 89%]
tests/contract/scaffold/test_package_boundaries.py ..................    [ 93%]
tests/contract/story/test_story_contract.py ........................     [ 98%]
tests/contract/workers/test_workers_contract.py .....                    [100%]

======================= 462 passed in 254.11s (0:04:14) ========================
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

======================= 279 passed in 1999.34s (0:33:19) =======================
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

fix5c's three known open findings (`chains/t031-fix5c/REVIEW.md`, card #518) are out of scope. Do not repeat them.
Anything else you notice outside F1–F3 and their diff becomes a card, not a finding.

Severity and scope tags:
- `[BLOCKING]` = the shipped code leaves a paid resource running or mis-billed, loses or double-counts money, or breaks a
  rule the brief states;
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

# Check of fixes: dramabox-t031-fix6

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `384b69c747...c7225ea768`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:3505 — F1 treats `VERIFIED_SOURCE_GONE` as proof of termination. The recovery binder also returns that result for a podless lease with no-create evidence. A `SUBMITTED` row in that state can now be failed without a verified termination or verified cleanup.
- [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1268 — F2 extends billing coverage only after the late bucket is stored. If the 15:00 bucket is verified while the 16:00 bucket is still open, readiness returns `BILLED` and permits settlement and storage release. Both ingestion paths then exclude the ordinary settled reservation, so the late bucket is dropped.
- [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1036 — F2 extends the terminating lease’s window only for allocation. On a warm-transferred pod, the budget posting still checks the stored window and falls back to the root lease. A late GPU charge for the receiving episode posts without its reservation and is omitted from that lease’s settlement total.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1880 — F3 checks the acquisition token and ignores the dispatch-slot token. `_advance` clears the slot when the drive returns but leaves the acquisition timestamp live. A plain sweep therefore skips an idle acquisition and can leave its pod billing for the remainder of the hour.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2265 — F3 runs the deadline fence before applying the CLI guard. A plain sweep can revoke a live coordinator and terminate its running phase’s pod without the audited override. The brief preserves fenced recovery for caller-supplied worlds.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2272 — F3 gates its fresh check on the pre-janitor snapshot. An acquisition that becomes `ACTIVE` while the billing pass runs bypasses the guard and can be terminated under its live coordinator. The guard also leaves a gap between checking ownership and starting shutdown.
```

Verify evidence from the fix round (tail of the verify log):

```
tests/contract/rendering/test_routing_contract.py ....                   [ 85%]
tests/contract/research/test_research_contract.py .........              [ 87%]
tests/contract/review/test_review_contract.py .............              [ 89%]
tests/contract/scaffold/test_package_boundaries.py ..................    [ 93%]
tests/contract/story/test_story_contract.py ........................     [ 98%]
tests/contract/workers/test_workers_contract.py .....                    [100%]

======================= 462 passed in 277.67s (0:04:37) ========================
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

======================= 279 passed in 2237.94s (0:37:17) =======================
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

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still
  fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags: `[BLOCKING]` = shipped code loses work, gives wrong results, or
breaks a stated rule of the brief; `[SHOULD-FIX]` = real but survivable; `[NIT]` = style;
`[prod]` = shipped code, `[test]` = tests and fixtures.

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

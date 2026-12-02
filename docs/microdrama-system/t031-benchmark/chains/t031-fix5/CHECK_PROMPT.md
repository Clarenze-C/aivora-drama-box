# Check of fixes: dramabox-t031-fix5

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `99de51dbba...32beb3e0ae`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:746 — Billing ingestion invokes the full janitor, whose lease queries span the database; sweeping experiment A can mark another same-namespace experiment’s stale lease RELEASING before A’s cleanup guard refuses it, disrupting unrelated work.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:1538 — The dry run builds the graph without calling validate_api_graph against the captured schema; missing required inputs pass this check and fail during submit_v2 after paid boot, violating P2.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:668 — The pre-pod check never reads canonical source objects or runs validate_input_bytes; missing, corrupted, malformed or oversized inputs pass and fail during staging after paid boot, violating P2’s required local validation.
```

Verify evidence from the fix round (tail of the verify log):

```
tests/contract/core/test_core_public_surface.py ...........              [ 33%]
tests/contract/core/test_core_routes_and_states.py ..................... [ 37%]
..                                                                       [ 38%]
tests/contract/editing/test_editing_contract.py .......                  [ 39%]
tests/contract/editing/test_variants_contract.py ..........              [ 41%]
tests/contract/fakes/test_fake_protocols.py ............................ [ 48%]
...                                                                      [ 48%]
tests/contract/fakes/test_fake_provenance.py ..........                  [ 50%]
tests/contract/fakes/test_media_fixtures.py .................            [ 54%]
tests/contract/memberships/test_membership_contract.py ..............    [ 57%]
tests/contract/pipeline/test_scheduling_contract.py ........             [ 59%]
tests/contract/publishing/test_facebook_contract.py .............        [ 62%]
tests/contract/publishing/test_instagram_contract.py .................   [ 65%]
tests/contract/publishing/test_publishing_contract.py .............      [ 68%]
tests/contract/publishing/test_tiktok_contract.py ...........            [ 70%]
tests/contract/publishing/test_youtube_contract.py ...............       [ 74%]
tests/contract/qa/test_observation_contract.py .....                     [ 75%]
tests/contract/qa/test_qa_contract.py ........                           [ 77%]
tests/contract/qa/test_repairs_contract.py .....                         [ 78%]
tests/contract/references/test_references_contract.py .............      [ 80%]
tests/contract/registry/test_registry_contract.py ..........             [ 83%]
tests/contract/rendering/test_comfy_contract.py .....                    [ 84%]
tests/contract/rendering/test_routing_contract.py ....                   [ 85%]
tests/contract/research/test_research_contract.py .........              [ 87%]
tests/contract/review/test_review_contract.py .............              [ 89%]
tests/contract/scaffold/test_package_boundaries.py ..................    [ 93%]
tests/contract/story/test_story_contract.py ........................     [ 98%]
tests/contract/workers/test_workers_contract.py .....                    [100%]

======================= 462 passed in 305.01s (0:05:05) ========================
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

======================= 279 passed in 2400.82s (0:40:00) =======================
make check: all offline checks passed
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

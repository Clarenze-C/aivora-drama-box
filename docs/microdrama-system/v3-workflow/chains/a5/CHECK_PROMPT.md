# Check of fixes: dramabox-a5

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `93c69a8fb6...28facdfc29`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:42 — The poll reads its endpoint from `<body>`, but the template places it on an inner `<div>`; every V3 page exits before registering polling or failure recovery.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:65 — Refresh updates only tab attributes, bars and badges; gate links, icons, Home lists and budget values remain stale even after successful polls.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:171 — The progress endpoint ignores episode selection, and its template URL carries none; polling always projects the first episode over whichever episode the operator selected.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/v3_base.html:24 — Tab links omit the selected episode whenever their primary action is disabled; clicking an unfinished tab silently switches episode 2 back to episode 1.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:98 — Tabs 6–8 complete at their starting states rather than their closing states; during RENDERING, rendering appears done with Next enabled while its running job appears under Edit.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:707 — Episode mini-steppers never inspect running jobs; the board reports not_started for an episode whose header correctly reports running, violating the shared status rules.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:239 — Recovery lists only operation-recovery candidates, excluding ordinary failed jobs and reconciling jobs without operations; blocked work can produce “nothing to recover” with no action available.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:334 — RESUME grants a RUNNING lease to a fabricated UI worker without executing or dispatching the job; normal workers cannot claim it, and unresolved operations return to reconciliation after lease expiry.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/v3_amendment_impact.html:49 — Confirm omits the episode_id submitted for the impact; episode-scoped amendments become season-scoped commands and fail revision/hash validation even when the shown impact is fresh.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:730 — The Home budget cap reads only the SEASON account; before STORY LOCK it reports zero despite an approved SEASON_SETUP budget, contradicting the displayed commitment and remaining capacity.
```

Verify evidence from the fix round (tail of the verify log):

```
$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a5-chain-verify-unit-basetemp tests/unit
........................................................................ [  2%]
........................................................................ [  4%]
........................................................................ [  6%]
........................................................................ [  8%]
........................................................................ [ 10%]
........................................................................ [ 12%]
........................................................................ [ 15%]
........................................................................ [ 17%]
........................................................................ [ 19%]
........................................................................ [ 21%]
........................................................................ [ 23%]
........................................................................ [ 25%]
........................................................................ [ 28%]
........................................................................ [ 30%]
........................................................................ [ 32%]
........................................................................ [ 34%]
........................................................................ [ 36%]
........................................................................ [ 38%]
........................................................................ [ 41%]
........................................................................ [ 43%]
........................................................................ [ 45%]
........................................................................ [ 47%]
........................................................................ [ 49%]
........................................................................ [ 51%]
........................................................................ [ 54%]
........................................................................ [ 56%]
........................................................................ [ 58%]
........................................................................ [ 60%]
........................................................................ [ 62%]
........................................................................ [ 64%]
........................................................................ [ 67%]
........................................................................ [ 69%]
........................................................................ [ 71%]
........................................................................ [ 73%]
........................................................................ [ 75%]
........................................................................ [ 77%]
........................................................................ [ 80%]
........................................................................ [ 82%]
........................................................................ [ 84%]
........................................................................ [ 86%]
........................................................................ [ 88%]
........................................................................ [ 90%]
........................................................................ [ 93%]
........................................................................ [ 95%]
........................................................................ [ 97%]
........................................................................ [ 99%]
..............                                                           [100%]
=============================== warnings summary ===============================
tests/unit/budget/test_t045_invoice_period.py::test_billed_zero_matches_an_empty_query_after_the_lag
  /root/AIVORA/drama-box/.scratch/a5-ui/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/a5-ui/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3326 passed, 2 warnings in 3728.16s (1:02:08)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a5-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 41%]
........................................................................ [ 49%]
........................................................................ [ 57%]
........................................................................ [ 65%]
........................................................................ [ 73%]
........................................................................ [ 82%]
........................................................................ [ 90%]
........................................................................ [ 98%]
.............                                                            [100%]
877 passed in 901.90s (0:15:01)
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

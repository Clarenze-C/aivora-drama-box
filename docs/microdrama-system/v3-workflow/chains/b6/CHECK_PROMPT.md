# Check of fixes: dramabox-b6

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `79e43c3762...f61ed42717`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:564 — Production intake accepts and queues a proposal, but the shipped production worker has no story handlers and never claims it. Production also omits the B2 prompt registration that the proposal job needs.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:503 — Production’s Retry uses the generic replacement path for story jobs. It reuses the failed generation’s call IDs and drops the original causation link, so Retry can replay failed content and lose the Revise notes linked to that job.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:500 — A job that reached its second architect call before the upgrade now tries to start a translation from the first architect result. The existing in-flight call blocks the new operation, and the handler skips the path that would settle it.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_ui.py:712 — A refused stale POST loses the operator’s draft if the gate closed while they were editing. The response renders the current running, rejected, or locked state, and those templates have no place for the submitted note or reason.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_forms.py:253 — A recorded Revise targeting the third proposal fails on replay if the next round has two proposals. Validation uses the latest round and returns 422 before the decision service can replay its stored success.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_forms.py:178 — The server accepts “Revise these too” for any bound episode, including when the page hides that action because there are no invalid dependents. The submission can close STORY LOCK and enqueue a regeneration.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_ui.py:775 — With the story read service unavailable, Tab 1 still renders enabled LOCK forms, but every submission returns `NOT_AVAILABLE` even when the decision service is present.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:610 — A schema-invalid stored intake escapes the progress read’s error handler. Tabs 1–3 return a JSON 422 before they can render the required error block with the shell intact.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/_v3_story_waits.html:37 — A normal in-flight model call displays a blocked warning and a “what stopped” panel. B-T12’s running state disappears while the provider is doing the work.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:293 — The P0.5 prop-demand finding remains open. A prop used sealed in one scene and opened in another loses its state and holder association in the derived demand. The build records that a contract ruling is required.
```

Verify evidence from the fix round (tail of the verify log):

```
169 passed in 184.82s (0:03:04)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b6-chain-verify-integration-basetemp tests/integration/llm_gateway tests/integration/scaffold tests/integration/script_maker tests/integration/validation
........................................................................ [ 42%]
........................................................................ [ 85%]
.........................                                                [100%]
169 passed in 1241.30s (0:20:41)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make v3-pilot
.venv/bin/python -m microdrama.pipeline.v3_pilot
[v3-pilot] microdrama V3 shell pilot — OFFLINE_MOCK, test handlers
[v3-pilot] season       {"ok": true, "season_id": "d3e4e4f8-8e93-5db3-b52a-3679dd833b10"} (HUMAN)
[v3-pilot] story_lock   {"ok": true, "action": "APPROVE", "episodes_created": 4} (HUMAN)
[v3-pilot] enqueue      {"ok": true, "jobs": 4} (auto)
[v3-pilot] workers      {"ok": true} (auto)
[v3-pilot] jobs         {"ok": true, "succeeded": 4, "failed": 0, "other": 0} (auto)
[v3-pilot] scheduler    {"ok": true} (auto)
[v3-pilot] outbox       {"ok": true, "dispatched": 24, "intents": 1, "delivered": 1} (auto)
/root/AIVORA/drama-box/.scratch/b6-tabs/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
[v3-pilot] shell        {"ok": true, "home_status": 200, "progress_status": 200} (auto)
[v3-pilot] done: 8 stages, 0 failed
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

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b6-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  3%]
........................................................................ [  6%]
........................................................................ [ 10%]
........................................................................ [ 13%]
........................................................................ [ 16%]
........................................................................ [ 20%]
........................................................................ [ 23%]
........................................................................ [ 27%]
........................................................................ [ 30%]
........................................................................ [ 33%]
........................................................................ [ 37%]
........................................................................ [ 40%]
........................................................................ [ 43%]
........................................................................ [ 47%]
........................................................................ [ 50%]
........................................................................ [ 54%]
........................................................................ [ 57%]
........................................................................ [ 60%]
........................................................................ [ 64%]
........................................................................ [ 67%]
........................................................................ [ 70%]
........................................................................ [ 74%]
........................................................................ [ 77%]
........................................................................ [ 81%]
........................................................................ [ 84%]
........................................................................ [ 87%]
........................................................................ [ 91%]
........................................................................ [ 94%]
........................................................................ [ 97%]
............................................                             [100%]
2132 passed in 8580.93s (2:23:00)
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

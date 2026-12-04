# Check of fixes: dramabox-c1

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `d68a61f1b7...59c60c7503`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/store.py:271 — An exact-version lookup also matches the current row. A request for a missing revision can return the current document, allowing a cast lock to bind a revision that does not exist.
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/locks.py:337 — `read_cast_lock` validates the body before checking the workflow. A valid V1 lock raises a schema `Conflict` instead of `WorkflowMismatch`.
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/store.py:109 — The scope resolver requires a track row before checking the season’s workflow. A cast document read against an existing V1 season without a track returns `NotFound` instead of `WorkflowMismatch`.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:524 — A prop held by a promoted extras role retains the old role’s demand ID. The demand list emits only the promoted character’s ID, leaving the prop’s holder unresolved.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:893 — The duplicate-reference validator omits voice entries. It can seal and persist a cast document whose repeated reference version makes it unusable by the identity-lock builder.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:814 — `VoiceCastingV3` accepts an audition with no casting sheet even though P8 explicitly requires that case to be refused.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:807 — An `other:` audition can bypass the required reason by using `REFERENCE_VERSION` as its candidate kind. The contract seals the invalid audition and the store accepts it.
```

Verify evidence from the fix round (tail of the verify log):

```
$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/c1-chain-verify-integration-basetemp tests/integration/llm_gateway tests/integration/scaffold tests/integration/script_maker tests/integration/validation
........................................................................ [ 42%]
........................................................................ [ 85%]
.........................                                                [100%]
169 passed in 1103.38s (0:18:23)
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
/root/AIVORA/drama-box/.scratch/c1-records/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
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

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/c1-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  3%]
........................................................................ [  6%]
........................................................................ [  9%]
........................................................................ [ 12%]
........................................................................ [ 15%]
........................................................................ [ 18%]
........................................................................ [ 21%]
........................................................................ [ 24%]
........................................................................ [ 27%]
........................................................................ [ 31%]
........................................................................ [ 34%]
........................................................................ [ 37%]
........................................................................ [ 40%]
........................................................................ [ 43%]
........................................................................ [ 46%]
........................................................................ [ 49%]
........................................................................ [ 52%]
........................................................................ [ 55%]
........................................................................ [ 58%]
........................................................................ [ 62%]
........................................................................ [ 65%]
........................................................................ [ 68%]
........................................................................ [ 71%]
........................................................................ [ 74%]
........................................................................ [ 77%]
........................................................................ [ 80%]
........................................................................ [ 83%]
........................................................................ [ 86%]
........................................................................ [ 89%]
........................................................................ [ 93%]
........................................................................ [ 96%]
........................................................................ [ 99%]
..................                                                       [100%]
2322 passed in 7934.31s (2:12:14)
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

# Check of fixes: dramabox-b5

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `92f6b9e107...4650248016`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/season_critic.py:534 — Closure revalidation skips tier-only, bible-only, and seam-only revisions and checks only episodes after the earliest target in other rounds. An unrelated Revise can therefore erase an unresolved `continuity-dependent` CRITICAL for a prop mismatch, leaving only a MAJOR and allowing Approve before the dependent pack is repaired.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/finalization.py:391 — Demand key recovery reads the first stored bible output. If a later accepted attempt introduces a seed prop that a pack references as `@1`, the key is missing and finalization fails before STORY LOCK opens.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/finalization.py:553 — The binding uses stored continuity from before the Revise for surviving packs. If episode 1 changes a prop holder and episode 2 never touches that prop, episode 2 can survive with the old holder in its stored state. A later episode 3 Revise then starts from the wrong holder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/season_rules.py:363 — Wardrobe effects remain valid for the rest of the episode. After authorized same-day changes from A to B and B to C, a third change back to B passes without an effect because the critic reuses the first authorization.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:278 — B-T8 requires exact scene usage for each prop and state. Derivation drops `state_key` and the prop-to-holder association, so a sealed prop and an opened prop collapse into one demand with no way to recover which scene uses each state or holder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/bible_revision.py:248 — A section-only Revise silently discards changes the model returns in the untargeted seam. The attempt succeeds even though L15 requires refusing output fields the handler would drop.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:435 — OR-1 requires the live lock approval from the same transaction. The query also accepts a committed approval, so a caller can pair its historical IDs with the current revision and enqueue at `current + 1` without a decision to advance the fence.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/story_lock_view.py:738 — Tab 3 uses a recomputed binding where it needs the persisted document. During a Revise it labels regenerated packs `current` even while the persisted binding still names their earlier versions. It also misses the missing-document blocker that Approve enforces.
```

Verify evidence from the fix round (tail of the verify log):

```
........................................................................ [ 85%]
.........................                                                [100%]
169 passed in 166.70s (0:02:46)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b5-chain-verify-integration-basetemp tests/integration/llm_gateway tests/integration/scaffold tests/integration/script_maker tests/integration/validation
........................................................................ [ 42%]
........................................................................ [ 85%]
.........................                                                [100%]
169 passed in 1154.15s (0:19:14)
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
/root/AIVORA/drama-box/.scratch/b5-lock/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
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

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b5-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  3%]
........................................................................ [  7%]
........................................................................ [ 10%]
........................................................................ [ 14%]
........................................................................ [ 18%]
........................................................................ [ 21%]
........................................................................ [ 25%]
........................................................................ [ 28%]
........................................................................ [ 32%]
........................................................................ [ 36%]
........................................................................ [ 39%]
........................................................................ [ 43%]
........................................................................ [ 46%]
........................................................................ [ 50%]
........................................................................ [ 54%]
........................................................................ [ 57%]
........................................................................ [ 61%]
........................................................................ [ 64%]
........................................................................ [ 68%]
........................................................................ [ 72%]
........................................................................ [ 75%]
........................................................................ [ 79%]
........................................................................ [ 82%]
........................................................................ [ 86%]
........................................................................ [ 90%]
........................................................................ [ 93%]
........................................................................ [ 97%]
.......................................................                  [100%]
1999 passed in 6433.62s (1:47:13)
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

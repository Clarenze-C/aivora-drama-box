A6a BRIEF: DONE

Written: `docs/microdrama-system/v3-workflow/a6a-build-brief.md` (329 lines, a5's shape) and `chains/a6a.toml` (TOML parses; `safety_path = true`, `size = "L"`, marker `A6a: ALL PACKAGES DONE`, basetemps `a6a-chain-verify-*`, review held to 20 Nov 10:40Z like A4/A5). Base cited: A4 head `ec6b96c`; launcher's head wins.

- **P0** `A6a-design-note.md` — fan-out API, registry, DDL, claim/retry/dead-letter, lock audit (L2 leaf; v1.4 proposals in report only)
- **P1** event registry + payload schemas — all §8.4 names, GD2 `track.wait_started` scope variant, GD3 `ops.llm_route_paused`/`resumed` (OG-5/OG-6), A6b's `summary.daily`/`buffer.low`/`slo.below` integer-only contract (closes OQ-5; identifiers recorded in report) → tests `tests/unit/contracts/test_v3_notification_events.py`
- **P2** migration 0040 + fan-out dispatcher + bot handler (no backfill, frozen handler list, `llm_gateway_cancel` required) → `test_outbox_fanout.py` — **A-T13: pre-registration events not sent**
- **P3** sender claim/send/outcome (§8.3 table, concurrent senders) → `test_notification_sender.py` — **A-T13: concurrent senders; crash before send**
- **P4** recovery, one `possible_duplicate` retry, persisted backoff, visible DEAD_LETTER → `test_notification_recovery.py` — **A-T13: crash after send; restart during ambiguous retry; restart during backoff; dead letter** (A5-Home gap filed as finding)
- **P5** messages/deep links/FILE credentials/fake-transport + live-switch refusal → `test_notification_messages.py` — **A-T13: no approval path** (send-only, no ingress)
- **P6** `test_a6a_at13.py` — every A-T13 clause end to end + V1-unchanged sweep (`test_core_outbox.py` green unedited)

Migrations 0040–0049 only; "Shared-registry edits" report section names the `CORE_PAYLOADS` literal, version-head lists and any handler-registry rows (`test_job_specs` expected untouched).

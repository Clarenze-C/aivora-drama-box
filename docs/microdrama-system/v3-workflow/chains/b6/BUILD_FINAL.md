B6 is built: P0.5 and P1–P7 are committed on `feat/b6-tabs` (head `79e43c3`, base `4650248`, eight commits, tree clean). The report carries `B6: ALL PACKAGES DONE` on line 3.

**Packages**
- **P0.5 `21acb33`** — carry-over: six of seven findings fixed, red then green each. B5-2 (the prop demand's `state_key`) is not built: it needs a field on B1's contract.
- **P1 `46be276`** — the read models of tabs 1 and 2, checked field for field against the sealed store.
- **P2 `8c9a72a`** — tabs 1–3 in the shell: the three denominators, the link rule and the stale view.
- **P3 `bda1fb7`** — Tab 1 and the intake page; the router is mounted once, before the UI router.
- **P4 `3f981a1`** — Tab 2: no gate, no form, `Next` is a link.
- **P5 `d1dab22`** — Tab 3, the STORY LOCK screen over B5's read model; a disabled Approve shows B5's blockers.
- **P6 `49d972e`** — the three form endpoints (NR-1, ruled): a target is never taken from the form, and nothing typed is dropped.
- **P7 `79e43c3`** — the three apps with the production app wired (NR-2, option A), the whole path from intake to `STORY_LOCKED` on one season, the V1 sweep, and the B-T12 clause map.

**Final test counts**
- End-of-build sweep on `79e43c3`, run once: 47 batches, **5,691 passed, 0 failed, 0 skipped** — unit 3,516, integration/pipeline 53, integration/v3 1,616 (whole directory), contract 506.
- `make lint`: "All checks passed!", 823 files already formatted. `make contracts-check`: 146 schemas / 118 valid / 190 invalid.
- No migration added; the tail is still `0081`–`0084`.

**What you should know**
- **One blind spot found and closed:** the stale-view test only read the poll script token by token; a mutation that made the banner dead stayed green. P7 adds a test that runs the real script in Node over the real page, and four mutations go red against it.
- **One deviation from the brief's expectations:** `test_a5_at7.py` was edited (the "ships with phase" count, 11 → 8), where the brief expected that suite unedited.

**Needs a ruling (stops nothing)**
1. **§10 route names:** confirm the defaults `/ui/v3/seasons/{id}/script`, `/bible`, `/episode-builder`, and `/ui/v3/seasons/new`.
2. **B5-2:** the prop demand's `state_key` and holders need a change to `S/contracts/`, which is closed to B6.
3. **F-1:** a model call in flight shows as ⚠ blocked in the header; the tab body already says "in flight".
4. **Production retry bindings (new):** `pipeline/production.py` binds no replacement factories for the story jobs, so a Retry there is the generic one. With NR-2 the story lane is now reachable in production; the fix is four composition rows outside the one the ruling named.

The report is `docs/microdrama-system/v3-workflow/b6-build-REPORT.md` (uncommitted, in the main checkout) and holds the C1 hand-off seam points; the design note beside it is at v0.1.9. The lesson about token-level script tests could not be proposed to the memory vault: learning governance is disabled.

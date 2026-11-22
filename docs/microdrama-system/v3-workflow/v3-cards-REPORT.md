V3 CARDS: DONE

# v3-cards — the open review findings from A4, A5, A6a and A6b

Worktree `/root/AIVORA/drama-box/.scratch/v3-cards`, branch `feat/v3-cards`, base `d62705e`
(`feat/v3-integrate`). Every item: red test first, then the smallest fix, one commit per item
(plus one lint follow-up). No rebase, squash, amend, force, push or stash; no other worktree
touched.

## Items

### C1 — #472 (A5, BLOCKING): the ordinary FAILED job's path out of BLOCKED_FAILED
- Commits: `5dfd082`
- Red: `test_recovery_lists_blocked_jobs_without_operations` failed on `no UI action`;
  `test_retry_enqueues_a_replacement_at_the_current_revision` (and the three other new tests)
  failed on the missing route; `test_recovery_pass_covers_an_ordinary_failed_job_with_an_unsettled_reservation`
  failed on the missing settlement candidate.
- Green: all 18 tests in `tests/integration/v3/test_ui_recovery.py` pass.
- Files: `src/microdrama/core/jobs.py` (new `JobService.retry_failed`: the V3 replacement job —
  `replaces_job_id`, same logical work, fence at the CURRENT revision, idempotent per
  (failed job, current revision); a stored payload that will not rebuild against its job type's
  contract is a visible `SchemaInvalid`), `src/microdrama/core/v3_recovery.py`
  (`discover_recovery_candidates` also selects ordinary FAILED jobs — the pass's paid arm already
  serves FAILED; the quarantine-evidence predicate stays scoped to cancelled/stale scopes, only
  the unsettled-reservation aftermath applies to ordinary failures), `src/microdrama/review/v3_ui.py`
  (`POST …/recovery/retry`, page principal + CSRF, foreign-scope NotFound, `NotAvailable` when the
  composition has no job service), `v3_recovery.html` (FAILED rows carry the Retry form),
  `tests/integration/v3/test_ui_recovery.py`.
- The BLOCKED_FAILED wait clears exactly as 0031's view defines: when the replacement SUCCEEDS.

### C2 — #475 (A6a, BLOCKING): the duplicate flag persists on every post-ambiguity attempt
- Commit: `fb44a46`
- Red: `test_429_on_the_flagged_retry_every_later_attempt_stays_flagged` failed
  (`rows[2]["possible_duplicate"] is False`); the flipped migrations assertion raised
  UniqueViolation on the second flagged attempt.
- Green: `tests/integration/v3/test_notification_sender.py` + `test_notification_recovery.py`
  (23) and `tests/integration/persistence/test_migrations.py` (18) pass.
- Files: `migrations/0070_v3_cards_duplicate_flag.sql` (drops 0040's
  `notification_attempts_one_duplicate` partial unique index — see Migration note),
  `src/microdrama/notifications/sender.py` (`claim_next` flags every attempt while
  `ambiguous_retries_used >= 1`; module docstring updated), the two test files.
- The test sequence is exactly the card's: AMBIGUOUS → flagged retry → 429 → retry → delivered;
  the delivered attempt is flagged (and the wire records `[False, True, True]`).

### C3 — #466 (A4): extension rewind refuses season release targets with the typed refusal
- Commit: `89a1d22`
- Red: `test_plan_extension_rewind_refuses_a_season_release_target` failed with the review's
  exact `KeyError: 'release_state'`.
- Green: the four amendment suites (35 tests) pass.
- Files: `src/microdrama/core/v3_amendments.py` (`_rewind_edges_key` resolves an extension scope
  against `REWIND_EXTENSION_KEY` only — the planning chain, mirroring the apply-side primitive),
  `tests/integration/v3/test_amendments_coordinator.py`.

### C4 — #467 / #423 (AT-8 root): the test waits on the worker's claim before asserting
- Commit: `05ad520` (test-only)
- Red: the documented flake (card #423 — the assertions assumed the production worker had
  claimed its sleeper when publication finished); a deterministic red is not producible without
  inducing scheduler starvation, so the red evidence is the card itself.
- Green: **AT-8 ×20: 20 passed, 0 failed** (the loop the brief requires); the full
  `test_runtime_lanes.py` suite (17) passes.
- Files: `tests/integration/v3/test_runtime_lanes.py` only. The production worker has no race
  here — the test asserted before the claim; nothing in `src/` changed for this item.

### C5 — #473 (A5): each tab shows progress for its own stage
- Commit: `2c24c5a`
- Red: `test_unopened_tabs_show_no_progress_from_other_stages` failed (unopened tabs showed the
  track's 100%).
- Green: `tests/unit/review/test_v3_tab_vector.py` (18) passes.
- Files: `src/microdrama/review/v3_progress.py` (new `_tab_progress`: the track's live aggregate
  belongs to the current tab and to done tabs; an unopened tab's denominator is indeterminate —
  `progress_bp` None with a basis naming the unopened stage), the test file.
- Design note: no job-type→stage mapping exists in phase A (phases B–G own the work screens), so
  the per-stage scoping uses the track position frontier — the only per-stage split derivable
  from phase-A data. This is not a NEEDS RULING: the card's must-hold ("one finished planning
  job doesn't show 100% on unopened planning tabs") is met without inventing a mapping.

### C6 — #474 (A5): the progress contracts join ALL_MODELS and the generated artifacts
- Commits: `94612bb`, plus `72868ae` (the full sweep's contract leg caught the pinned
  `len(CORE_PAYLOADS) == 75` ratchet — the nine registrations make 84; pin and provenance
  comment updated, contract suite re-run green)
- Red: `microdrama.contracts.build --check` reported 28 problems (missing schemas/examples for
  the nine models).
- Green: regenerated with the repo's generator (`make contracts` → `--write`); `--check` OK:
  **136 schemas, 108 valid and 174 invalid examples**.
- Files: `src/microdrama/contracts/registry.py` (nine models in `V3_CORE_PAYLOADS`),
  `src/microdrama/contracts/examples.py` (one valid builder + one invalid case each),
  `tests/contract/contracts/test_generated_contracts.py` (the ratchet pin),
  `contracts/schemas/v3/*`, `contracts/examples/v3/*`, `contracts/examples/v3/manifest.json`.

### C7 — #476a (A6a): rendering validates against the registered payload schema
- Commit: `e183a1b`
- Red: verified by reverting the fix via a patch round-trip — both new tests failed (empty
  payload rendered `/gates/None`; the end-to-end intent delivered).
- Green: `tests/integration/v3/test_notification_messages.py` (12→14 tests) passes.
- Files: `src/microdrama/notifications/messages.py` (`render_message` validates the payload
  against `NOTIFICATION_EVENT_SCHEMAS[event_type]` first; the error names the first failing
  field's loc, never the values), the test file (unit render + end-to-end through dispatcher
  and sender: the intent dead-letters visibly, attempt FAILED_PERMANENT/RENDER_INVALID,
  nothing sent).

### C8 — #476b (A6a): an unavailable SLO metric carries none of its values
- Commit: `56d515e`
- Red: `test_an_unavailable_slo_metric_carries_none_of_its_values` (partial values accepted) and
  the extended `test_gated_scope_reports_unavailable_and_alerts_nothing` (scheduler emitted
  `window_days=7`, `catchup_count=0` when unavailable) both failed.
- Green: `tests/unit/contracts` + both scheduler suites (50) pass; contracts-check still OK.
- Files: `src/microdrama/contracts/v3.py` (`SloBlock._availability` is all-or-none across
  approved_count/window_days/catchup_count), `src/microdrama/scheduling/service.py` (the gated
  summary emits the clean unavailable form), the two test files.

### C9 — #476c (A6a): a missing credential file is the CLI's named startup error
- Commit: `f585708`
- Red: the new subprocess test failed with returncode 1 and a traceback.
- Green: exit 2, the path named on one stderr line, no traceback.
- Files: `src/microdrama/notifications/__main__.py` (catches `NotificationCredentialsError`,
  prints `notification sender startup failed: …`, returns 2 before any pool opens),
  the test file.

### C10 — #476d (A6a): success requires `ok is True`
- Commit: `dc13572` (note: the commit message's backticked code snippet was eaten by the
  committing shell — the sentence reads "The check is now — only boolean true delivers"; the
  diff is correct)
- Red: `test_success_requires_ok_is_boolean_true` failed (`"ok": "false"` classified DELIVERED).
- Green: AMBIGUOUS/MALFORMED for the truthy non-boolean; boolean true still DELIVERED.
- Files: `src/microdrama/notifications/transport.py` (`payload.get("ok") is not True`), the test
  file.

### C11 — #476e (A6a, test): the concurrent-sender proof runs two real processes
- Commit: `130947a` (test-only)
- Red: the card itself — the old clause 3 ran two threads over one in-memory transport, which
  cannot prove the brief's two-process clause (no runtime red exists for a test-shape defect).
- Green: `tests/integration/v3/test_a6a_at13.py` (9) passes — two real
  `python -m microdrama.notifications --interval 0.2` senders race the claim on the shared
  database; exactly one CLAIMED attempt, one DELIVERED, both alive together at resolution.

## Migration note (C2)

One migration was unavoidable: `0070_v3_cards_duplicate_flag.sql` (in the allowed 0070–0079
range) drops `notification_attempts_one_duplicate`, 0040's partial unique index capping the
flag at ONE attempt per intent. C2's requirement — every later attempt flagged until a
definitive outcome — is directly incompatible with that index; the retry COUNT
(`ambiguous_retries_used`, dead-letter on a second ambiguity) still caps ambiguity retries
globally, and the provability trigger (a flagged attempt requires an earlier AMBIGUOUS attempt)
is untouched. The eleven package-upgrade tests that assert the migration tail gained `0070`.

## Full sweep (once, at the end)

- lint: `ruff check src tests tools` — **All checks passed**; `ruff format --check` — **708 files
  already formatted** (after commit `9ae4fdb`, the lint follow-up).
- tests/unit: **3347 passed** in 1:00:16 (under `systemd-run -p CPUQuota=45%`).
- tests/integration/pipeline: **53 passed** in 12:26.
- tests/integration/v3 + tests/contract: the sweep leg ran **1012 passed, 1 failed** — the one
  failure was `test_every_spec_payload_has_valid_and_invalid_examples`, the C6 ratchet pin
  (`len(CORE_PAYLOADS) == 75` vs the nine new registrations). Fixed in `72868ae`; the contract
  suite re-ran **484 passed** (the v3 integration portion of the leg: 529 passed, unaffected).
  Final state: green.

## AT-8 ×20

**20 passed, 0 failed** (the loop the brief requires; see C4).

## NEEDS RULING

None. Every item was decidable from the cards, the package briefs and the existing code.

## Resume here

Done. All eleven items are committed on `feat/v3-cards` (C1 `5dfd082`, C2 `fb44a46`,
C3 `89a1d22`, C4 `05ad520`, C5 `2c24c5a`, C6 `94612bb` + `72868ae`, C7 `e183a1b`,
C8 `56d515e`, C9 `f585708`, C10 `dc13572`, C11 `130947a`, lint follow-up `9ae4fdb`), the
full sweep is green (lint clean; unit 3347; pipeline 53; v3 529; contract 484 — the one sweep
failure, C6's ratchet pin, is fixed and re-run green), and AT-8 passed 20/20. Not pushed (the
runner pushes). Next: the runner's review/fix/check round on this branch.

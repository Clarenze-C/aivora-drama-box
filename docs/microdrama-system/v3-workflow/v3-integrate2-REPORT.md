V3 INTEGRATE2: DONE

# V3 integrate2 report — v3-cards + A6c on `feat/v3-integrate2`

**Base SHA (`git rev-parse HEAD` at start): `d62705efa4f71a9a4229fce7b70b04c344db1bbb`**
(`feat/v3-integrate`, the shipped integrate head.)

Branch heads merged (both verified ancestors of HEAD, in order):

| Package | Branch | Head SHA | Merge commit |
|---|---|---|---|
| v3-cards (C1–C11, the open review findings) | `feat/v3-cards` | `825ba4d2a7c54aa9342cee84852f285a360f8850` | `03a8903` |
| A6c (production compositions, qualifications, v3 pilot) | `feat/a6c-prod` | `e871e2e9e8c8784baffb9f156b496316c86b9b5b` | `2dc39d2` |

Both branched from `d62705e`; the cards chain SHIPped clean (0 open BLOCKING), the A6c chain
stopped for the operator with 1 open BLOCKING — merged as-is per the brief (see Known open).

## Merge 1 — v3-cards (`03a8903`)

**Conflicts: none** (cards descends from the base; the tree became exactly cards' tree).
Both chain rulings pending at integrate time were fixed ON the cards branch: C1 covers A5's
`v3_ui.py:239` BLOCKED_FAILED retry path, C2 covers A6a's `sender.py:157` duplicate-flag
persistence — neither remains open.

Targeted tests (offline env, CPUQuota 45%, basetemp `/tmp/claude-0/v3-integrate2-cards-basetemp`):

| Lane | Result |
|---|---|
| `make lint` | clean ("All checks passed!", 708 files already formatted) |
| C1–C5, C7, C9–C11 files (`test_ui_recovery`, `test_notification_sender`, `test_notification_recovery`, `test_notification_messages`, `test_a6a_at13`, `test_amendments_coordinator`, `test_runtime_lanes`, unit `test_v3_tab_vector`) | **154 passed** (207 s) |
| `test_migrations.py` + `test_schema_catalog.py` + `tests/contract` (C2's 0070 tail, C6's ratchet) | **506 passed** (369 s) |

## Merge 2 — A6c (`2dc39d2`)

**Conflicts: 1 file** — `tests/integration/persistence/test_migrations.py`, 11 regions, all the
same union shape (both sides appended their migration number after `"0050"` in the same
list/assertion): resolved as `"0050", "0060", "0070"` in all 4 multi-line head lists, the
populated-upgrade list and the 7 single-line `migrate(dsn) == […]` assertions. Both sides'
semantics hold — every branch's to-head path now carries both A6c's 0060 and cards' 0070.

**Auto-merged overlap files, verified both-sides-intact** (A6c's report section
"Shared-registry edits" named them; each carries BOTH the card fix and A6c's change):

1. `src/microdrama/notifications/__main__.py` — C9's credential pre-check (named one-line
   startup error, exit 2, no traceback, before any pool opens) AND A6c's production arm
   (`production_sender_transport`), `MICRODRAMA_SKIP_MIGRATE` guard and docstring updates.
   Read line-by-line; no side lost anything.
2. `tests/contract/contracts/test_generated_contracts.py` — cards' pin
   `len(CORE_PAYLOADS) == 84` AND A6c's version pin `2.19.0` (different lines, both green).
3. `tests/integration/v3/test_a6a_at13.py` — C11's two-real-process concurrent-sender proof
   (`test_at13_concurrent_senders`) AND A6c's P4 rewrite of the pre-A6c-hook pin in
   `test_at13_no_approval_path_and_no_ingress`.
4. `tests/integration/v3/test_notification_messages.py` — cards' C7 render-validation pair,
   C9 CLI pair and C10 boolean-true test (14 tests total) AND A6c's P7b rewrite of
   `test_the_default_composition_is_the_fake_transport`.

**Semantic fix inside the merge commit (not a conflict hunk):** cards' nine new
`contracts/schemas/v3/*` files were generated at 2.18.0 while A6c bumped CONTRACT_VERSION to
2.19.0 (every `$id` embeds the version). Resolved by running the repo's own generator
(`make contracts` → `--write`) on the merged tree: only the nine `$id` lines changed
(`urn:microdrama:contracts:2.18.0:…` → `2.19.0:…`); `--check` reports
**2.19.0: 136 schemas, 108 valid and 174 invalid examples; OK** — cards' exact counts at
A6c's version. Both hold.

**Semantic follow-up (fix commit, proven by the merge):** A6c's own
`test_a6c_0060_provider_qualifications_upgrade` asserted `migrate(dsn) == ["0060"]` and
filtered only `"0060"` out of the after-checksums. On the merged tree the 0050→head path
applies 0060 AND 0070, so the test failed exactly there (targeted run: **1 failed, 22 passed**,
line 2030 tail assert). Fixed in `9757d42` — the assert becomes `["0060", "0070"]`, the
checksum filter excludes both; re-run **23 passed**. Same class as integrate's `d62705e`.
0070 drops only an index, so the test's row-survival and checksum comparisons stay valid.

Targeted tests (basetemp `/tmp/claude-0/v3-integrate2-a6c-*-basetemp`):

| Lane | Result |
|---|---|
| `make lint` | clean (712 files already formatted) |
| `test_migrations.py` + `test_schema_catalog.py` | **1 failed, 22 passed** → after fix `9757d42` **23 passed** |
| `test_production_composition.py` + `test_v3_pilot.py` + `test_serve_entries.py` + `test_composition.py` + unit `test_config.py` | **73 passed** (160 s) |
| `test_a6a_at13` + `test_notification_messages` + `test_notification_sender` + `test_notification_recovery` + `test_generated_contracts.py` | **54 passed** (61 s) |
| `make v3-pilot` (offline env) | **8 stages, 0 failed**, `out/v3-pilot/run-report.json` |

## Shared-registry reconciliation table

| Registry | cards entries | A6c entries | Merged result |
|---|---|---|---|
| `microdrama/migrations/` | `0070_v3_cards_duplicate_flag.sql` (allowed 0070–0079) | `0060_v3_provider_qualifications.sql` (0060–0069) | both; no duplicate numbers; 0060 byte-identical to `feat/a6c-prod` (sha256 `2102a514ec12796c19f98ab420be07673d6e95e6a3e9337269f36b4caf7d0fda` = the A6c receipt) |
| `EXPECTED_TABLES` (test_migrations.py) | — | + `provider_qualifications` (`# A6c (0060)` row) | A6c's |
| version-head lists / `migrate(dsn)` asserts (test_migrations.py, 11 sites) | +`"0070"` | +`"0060"` | every site carries `"0050", "0060", "0070"` |
| test_migrations.py tail upgrade tests | none new (C2 flipped A6a's 0040 test assertions: index cap gone) | `test_a6c_0060_provider_qualifications_upgrade` | both; A6c's test tail + checksum filter extended to 0070 in fix `9757d42` |
| `notifications/__main__.py` | C9 credential pre-check | production arm + SKIP_MIGRATE + docstrings | both, verified line-by-line |
| `V3_CORE_PAYLOADS` (registry.py) | +9 models (75 → 84) | — | 84; pin green |
| CONTRACT_VERSION + schemas | nine new v3 schemas (generated at 2.18.0) | 2.18.0 → 2.19.0, `ReadinessView.scheduler`, all `$id`s bumped | regenerated at 2.19.0 via `make contracts` (nine `$id`s rewritten); 136 schemas / 108 valid / 174 invalid, `--check` OK |
| `test_generated_contracts.py` pins | count 84 | version 2.19.0 | both |
| `test_a6a_at13.py` | C11 two-real-process proof | pre-A6c-hook pin → wiring assert | both |
| `test_notification_messages.py` | C7/C9/C10 tests (12 → 14) | P7b default-composition assert | both (14 tests) |
| Makefile | — | `v3-pilot` target | A6c's |
| job specs registry | — | — (sender is a process, not a job) | no edit — `test_job_specs` green inside the contract lane |

## Migration list check

Merged `microdrama/migrations/` tail: `… 0036_v3_amendments.sql, 0040_v3_notifications.sql,
0050_v3_scheduler_periods.sql, 0060_v3_provider_qualifications.sql,
0070_v3_cards_duplicate_flag.sql`. No duplicate numbers (number extraction + `uniq -d`:
empty). `0060` byte-identical to `feat/a6c-prod` (git diff empty; sha256 above). No
renumbering; no 0037–0039 exist.

## Known open (operator ruling — NOT fixed here, per the brief)

1. **A6c chain STOP** `src/microdrama/pipeline/production.py:588` — qualification refusals
   still exhaust notification retries: `NOT_SENT` consumes `attempts_used`, so with the
   default eight attempts / 60 s delay, ~7 minutes of expiry dead-letters the unsent intent as
   `ATTEMPTS_EXHAUSTED`, preventing delivery after requalification (A6c chain report,
   "Blocking findings still open: 1"). The A6c chain's fix attempt "delays the listed failure
   instead of resolving it" per the check. Merged as-is per the brief's instruction.

The two rulings open at integrate time (A5 `v3_ui.py:239`, A6a `sender.py:157`) are fixed by
cards C1 and C2 respectively — no longer open.

## Full sweep (once, at the end; offline env, CPUQuota 45%, `-p no:cacheprovider`, per-lane basetemp under `/tmp/claude-0/v3-integrate2-*`)

| Lane | Result |
|---|---|
| `make lint` | clean ("All checks passed!"; 712 files already formatted) |
| unit: contracts + scaffold + analytics + api | **130 passed** (95 s) |
| unit: core | **455 passed** (248 s) |
| unit: llm + memberships | **192 passed** (107 s) |
| unit: pipeline + publishing | **371 passed** (146 s) |
| unit: community + budget | **306 passed, 1 warning** (220 s) |
| unit: qa + references + registry | **565 passed** (720 s) |
| unit: research + review + story | **488 passed** (432 s) |
| unit: editing | **106 passed, 1 warning** (963 s) |
| unit: rendering | **523 passed** (691 s) |
| unit: testing_harness + workers + test_lock_tracer.py | **216 passed** (133 s) |
| `tests/integration/v3` + `tests/contract` | **1,055 passed** (1,231 s) |
| `tests/integration/pipeline` | **53 passed** (784 s) |
| AT-8 alone ×20 (`test_at8_isolation_two_processes_serve_their_own_queues`) | **20/20 passed** |
| `make v3-pilot` (offline env) | **8 stages, 0 failed** |

**Totals: `tests/unit` 3,352 passed, 0 failed** (cards' 3,348 + A6c's 4 net-new config/flag
cases; every `tests/unit` dir in exactly one lane); v3+contract 1,055; pipeline 53 —
**4,440 sweep tests green, 0 failed.** The two `1 warning` lanes (budget, editing) are
warnings, not failures — unchanged from every previous sweep. No known-red waivers needed:
AT-8 did not flake (20/20), no `ffmpeg failed:` watchdog kill appeared.

## Acceptance tests

- **AT-1** PASS — `git log --merges --first-parent --format=%s d62705e..HEAD` lists exactly two
  merges in order: cards (`03a8903`) then A6c (`2dc39d2`);
  `git merge-base --is-ancestor` holds for `feat/v3-cards` and `feat/a6c-prod`.
- **AT-2** PASS — no duplicate migration numbers; A6c's 0060–0069 range holds exactly one file
  (`0060`), byte-identical to `feat/a6c-prod` (empty git diff; sha256 matches the A6c receipt);
  `tests/contract` (migration + catalog contracts) green inside the 1,055-test lane.
- **AT-3** PASS — `make lint` clean; full `tests/unit` **3,352 passed, 0 failed**;
  `tests/integration/v3` + `tests/contract` **1,055 passed** (no AT-8 flake — it passed within
  the lane and 20/20 standalone).
- **AT-4** PASS — `make v3-pilot` **8 stages, 0 failed** (offline env, run on the final tree);
  AT-8 **20/20**.
- **AT-5** PASS — every card C1..C11's red→green test named in `v3-cards-REPORT.md` ran by node
  id in one lane on the merged tree: **14 passed** (C1 ×3, C2, C3, C5, C6, C7 ×2, C8 ×2, C9,
  C10, C11; C4's AT-8 proof is the 20/20 loop).

## Fix commits

1. `9757d42` `fix(microdrama): v3-integrate2 - a6c's 0060 upgrade test asserted its migration
   was the tail` — the to-head assert becomes `["0060", "0070"]` and the checksum filter
   excludes both (proven: exactly `test_a6c_0060_provider_qualifications_upgrade` failed
   1/23 before; 23 passed after).

(The nine regenerated `$id` lines are part of the A6c merge commit's conflict resolution —
the repo's own generator, no hand edits.)

## NEEDS RULING entries

None.

## Resume here

**Nothing left for the builder.** `feat/v3-integrate2` (worktree `.scratch/v3-integrate2`)
holds: base `d62705e` → merge cards `03a8903` → merge A6c `2dc39d2` → fix `9757d42` (HEAD,
tree clean, never pushed, no rebase/squash/amend/force). Every targeted lane and the full
sweep are green (4,440 sweep tests + AT-8 ×20 + v3-pilot); AT-1…AT-5 all PASS; no NEEDS
RULING entries. The one Known-open item (A6c `production.py:588`) is merged as-is per the
brief and awaits the operator's ruling. Next: the runner's review/fix/check round on this
branch.

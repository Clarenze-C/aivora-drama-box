# C1 BUILD: IN PROGRESS — P0.5 and P1–P13 done; P14 next

**Status (2 Dec 2026, session 5; sessions 1–4 ended on the z.ai limit): Step 0 done; P0.5's two commits and P1–P13 are in; nothing is stopped.**

**Base SHAs.** `C1_BASE = f61ed42717f60e43541de1c9e6011d4468bb4c56`; `C1_SOURCE_BASE = 7d007c0a7ca78dfcbae6ac6f711f674bc502aae0` — (`C1_BASE` = the shipped `feat/b6-tabs` head, the launcher's base; `C1_SOURCE_BASE` = P0.5 commit (2), the V1 lock-order correction — P0.5 commit (1) is `71cc7e3`. Worktree `/root/AIVORA/drama-box/.scratch/c1-records`, branch `feat/c1-records`.)

## Resume here

- **Done:** Step 0; P0.5 (`71cc7e3`, `7d007c0`); P1 (`98b17f0`); P2 (`918ea11`); P3 (`2728217`); P4 (`2628720`); P5 (`79d6551`); P6 (`66e1ba6`); P7 (`691ec42`); P8 (`eb144dd`); P9 (`b7a10e2`); P10 (`5cc61f8`); P11 (`f888a80`); P12 (`341f333`); P13 (`8e76a3b` — tree `97e601e` = `wip/c1-p13` `33590f3`).
- **Next — P14 (the crossing register, the consolidated upgrade, the source pins; tests only):** session 4's draft is at `/tmp/claude-0/c1-stage/p14/` — `tests/integration/v3/test_c1_crossing_register.py` (31 KB, 15 cases; assembled from `register_a/b/c.py`; dry-run 15 passed at 20:45Z) and `tests/integration/persistence/test_c1_upgrade.py` (dry-run 1 passed at 20:48Z). **It has not been read against the brief and the note, nor run after P13's ranked tail.** Steps: read every case against the brief's P14 list and note §4.1; apply to the tree; `make lint`; red on a fresh export of HEAD (`export_head.sh p14` + the two files) and the four `git diff` pins' mutation checks in a DETACHED scratch worktree (`git worktree add --detach <scratch> HEAD`; `wt-p14dry` is registered at `341f333` — remove it with `git worktree remove`, never `rm`); re-run `tests/integration/persistence` and the WHOLE `tests/contract`; the fragment `report/pkgs/p14-register.md`; the note's build-log entry; one commit. Then the end-of-build sweep on the final tree (`/tmp/claude-0/c1-sweep/`: `sweep_plan.py` → `spec/spec-*.txt`, `sweep.sh <spec files>` in chains ≤ 42 min, logs `logs/SUMMARY.txt`; est ≈ 291 min; one `c1-*` unit at a time — never while another batch runs), `make lint` + `make contracts-check`, the clean-checkout regeneration, the `final/` sections, the marker.
- **The scratch worktree `wt-p13`** (`/tmp/claude-0/c1-basetemp/wt-p13`, detached at `33590f3`) is removed with `git worktree remove` once the report's mutation table is written; `wip/c1-p*` branches are never merged.
- **This report is ASSEMBLED** by `/tmp/claude-0/c1-tools/sync_report.py` from `/tmp/claude-0/c1-stage/report/` (`state.json`, `p05.md`, `step0.md`, `pkgs/pNN-*.md`, `lessons.md`, `final/*.md`): edit a fragment and re-run it — never the assembled file. Still owed in `final/`: the C-T1 map, the lock-audit table, the mutation-check table (one pointer per package), the migration tail re-audit, Design-note edits, hand-off seam points, LOCK-ORDER proposals, Shared-registry edits, anchor drift, the sweep's result, deviations, pending rulings.
- **Tools:** `run.sh <label> <pytest args…>`; `chain2.sh <name> <batches-file>` (`label|timeout|paths`, stops at the first red); `run_export.sh <label> <export>/microdrama <args…>`; `export_head.sh <name>`; `bash /tmp/claude-0/c1-tools/wip_red.sh wip/<branch> <msg> <paths…>`; `python3 -I /tmp/claude-0/c1-scripts/pkg_mut2.py <scratch worktree> <sha> <spec>` (multi-pair blocks, a baseline pass first; a collection error is BROKEN, not a red). Logs and summaries: `/tmp/claude-0/c1-logs/`. A background batch is awaited with `tail --pid` (a headless session cannot end its turn).
- **Measured on this host:** the whole `tests/integration/persistence` ≈ 4 min; `test_b_t5_planning_role.py` ≈ 1 min; the references lane ≈ 2.3 min; `tests/integration/pipeline` ≈ 11–14 min; `tests/contract` ≈ 6 min; the sweep plan (B6's junit costs) ≈ 291 min: unit 76, pipeline 13, v3 168, persistence 3, contract 8.5, validation 20, the rest 3.

## Status table

| Package | Commit | State |
|---|---|---|
| P0.5 (1) the B6 carry-over + `prop_states` | `71cc7e3` | done |
| P0.5 (2) the V1 LO-1 correction | `7d007c0` (= `C1_SOURCE_BASE`) | done |
| P1 0085 `v3_cast_documents` + `cast_pick_items` | `98b17f0` | done |
| P2 0086 `cast_pick_votes` (OR-4 B) | `918ea11` | done |
| P3 0087 `botnoi_voice_catalog` | `2728217` | done |
| P4 0088 `provenance_records` | `2628720` | done |
| P5 0089 `voice_uploads` | `79d6551` | done |
| P6 0090 the relaxation + the guards + the two columns | `66e1ba6` | done |
| P7 0091 the queue lanes | `691ec42` | done |
| P8 the `v3_cast` family + the contract bump | `eb144dd` | done |
| P9 `CastV3Store` | `b7a10e2` | done |
| P10 kinds + the typed reference builder/reader | `5cc61f8` | done |
| P11 locks + the three V1 lookups | `f888a80` | done |
| P12 row records + the DDL agreement | `341f333` | done |
| P13 the tracer's C tail | `8e76a3b` | done |
| P14 the register + the consolidated upgrade + the source pins | — | pending |
| the end-of-build sweep + the clean-checkout regeneration | — | pending |
## P0.5

### Commit (1) — the B6 carry-over and `prop_states`

`chains/b6/CHECK.md` is NO-GO with five BLOCKING findings. Four are carried here; each is fixed as B6's own code with
one test that is red on a pristine export of `f61ed42` (`/tmp/claude-0/c1-basetemp/head`, pytest
`-o pythonpath=<export>/microdrama/src`) and green here. Red lines on `wip/c1-p0.5-red` (`eae7a49`: the test files
alone over `f61ed42`).

| Finding (`chains/b6/CHECK.md`) | The fix | Test — red on `f61ed42` → green |
|---|---|---|
| `review/v3_progress.py:610` — Tab 3 omitted the required error block once a valid Bible stood | `review/v3_story_ui.py` `_story_body`: the intake is read **first**, so an unreadable intake is the tab's error block and no gate form stands over it | `tests/integration/v3/test_c1_carry_over.py::test_a_schema_invalid_intake_renders_the_error_block_on_the_story_tab_at_an_open_gate` — red `assert ('data-testid="error"' in '<!doctype html>…')` (Tab 3 carried no error block at an open gate) |
| `review/v3_story_ui.py:597` — a refused Tab 1 POST re-rendered over an unreadable proposal answered a 500 and lost the draft | `review/v3_story_ui.py`: `unsent_draft(values, script.round.proposals if script is not None else ())` — the draft never depends on the round | `::test_a_refused_tab1_post_whose_round_cannot_be_read_keeps_the_draft_and_is_never_a_500` — red `(500, 'Internal Server Error')`, `assert 500 < 500` |
| `review/v3_story_forms.py:217` — a NEW guard refused the replay of a recorded "Revise these too" POST (422) after regeneration cleared its dependent | `review/v3_story_views.py` `activation_invalid_dependents` (the episodes the form's OWN activation opened over — its binding document's pinned season report); `story_v3/story_lock_view.py` `invalid_dependents` (the one rule, read by the view and by the resolver); `v3_story_ui.py` `_tab_of` | `::test_a_recorded_revise_these_too_replays_after_regeneration_clears_its_dependent` — red `(422, 'SCHEMA_INVALID "Revise these too" takes a note only for an episode the round left invalid … too_episode_4 …')`, `assert 422 == 303` |
| `story_v3/demand_list.py:293` — a prop's states and holders per scene collapsed into one demand (**ruled 1 Dec: C1's P0.5 carries it**) | `contracts/v3_story.py`: `LogicalDemandV3.prop_states: list[PropStateUsageV3]` (`state_key`; `usage: list[PropStateSceneV3]` — `episode_number`, `scene_ids`, `holder_character_demand_id`), default empty, **excluded from every dump while empty** (a list sealed before the field existed and one with an empty list seal to the same bytes); only a PROP demand may carry it. `story_v3/demand_list.py`: the reference carries `state_key` and `holder`; the derivation groups a prop's scenes by `(state, episode, holder)`; `check_demand_list` names a used-but-unlisted and a listed-but-unused prop state | `tests/integration/v3/test_v3_demand_list.py::test_a_prop_used_in_two_states_lists_each_states_exact_scenes` (B5's own red test, `wip/b5-fix1-red` `975cc8d`, re-typed) — red `assert [] == ['closed', 'open']` → `{1: ['scene-1']}` and `{1: ['scene-3']}` |
| `pipeline/production.py:564` — the production worker claims no story job | **NOT in C1** (`DECISIONS.md` 1 Dec: phase G, §3.1; a card). `api/worker.py` and `test_each_app_serves_every_b6_route[production]` untouched | — |

- **Generated contract:** `make contracts` rewrote **one** file, `contracts/schemas/v3_story/SeasonDemandListV3.schema.json`
  (+71 lines: `prop_states`, the `PropStateUsageV3` and `PropStateSceneV3` `$defs`). Counts unchanged —
  `make contracts-check`: `contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK`. No
  `CONTRACT_VERSION` bump; **no pin changed**: `tests/contract` ran unedited (506 passed).
- **B6's scope pin, a listed test edit** (`tests/integration/v3/test_b6_end_to_end.py::test_no_v1_route_handler_or_template_file_changed`):
  it compared the **checkout** with B6's base, so the authorized carry-over read as drift — red on this tree:
  `AssertionError: ['microdrama/contracts/schemas/v3_story/SeasonDemandListV3.schema.json',
  'microdrama/src/microdrama/contracts/v3_story.py', 'microdrama/src/microdrama/story_v3/demand_list.py',
  'microdrama/src/microdrama/story_v3/story_lock_view.py']`. It now reads B6's shipped diff from the repository's
  **objects** — `git diff BASE..SHIPPED`, `SHIPPED = f61ed42…` — and keeps every assertion over the same hunks (the
  listed rows, the two one-line template hunks, the tab tables and the rule order byte for byte, the unchanged
  templates byte for byte): B6's review SHOULD-FIX (`test_b6_end_to_end.py:1044`, L55). Green: `1 passed in 3.47s`.
  No assertion is weakened: a commit has no untracked files, so `created` is empty by construction.
- **Green:** `tests/integration/v3/test_c1_carry_over.py tests/integration/v3/test_v3_demand_list.py` → `16 passed in
  159.29s (0:02:39)` (p05-green1).
- **Re-run (this tree; every file last written before the batches started):**

| Batch | Result |
|---|---|
| `tests/contract` | `506 passed in 357.18s (0:05:57)` |
| `tests/unit/contracts tests/unit/review` | `434 passed in 400.60s (0:06:40)` |
| `tests/integration/v3/test_ui_story_forms.py` | `26 passed in 585.11s (0:09:45)` |
| `tests/integration/v3/test_ui_tab1_script.py test_ui_tab2_bible.py test_ui_tab3_story.py` | `48 passed in 501.85s (0:08:21)` |
| `tests/integration/v3/test_b6_end_to_end.py test_v3_story_lock_view.py test_v3_story_views.py` | `54 passed in 958.05s (0:15:58)` |
| `tests/integration/v3/test_b5_end_to_end.py test_v3_story_lock_binding.py test_v3_story_lock_decisions.py` | `63 passed in 1131.09s (0:18:51)` |
| `tests/integration/v3/test_b5_carry_over.py test_story_v3_season_critic.py test_v3_episode_assembly.py test_v3_tier_revalidation.py` + `tests/unit/review/test_v3_story_forms_pure.py` (186 collected) | rc=124 at the 1100 s limit **after** `169 passed in 1096.43s` — the timeout's KeyboardInterrupt cut the run at 77 %; the two cut files re-run alone: **`26 passed in 296.79s (0:04:56)`** |

- **Gates (their own lines):** `make lint` → `All checks passed!` / `825 files already formatted`; `make contracts-check` →
  `contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK`.
- A first draft of the two slow carry-over tests errored on the oracle, not on behaviour (`red-p05-slow.log`: "a
  story_v3 call kind no oracle maps (OB-3: add its pin)" — the module lacked B5's `every_frozen_call_passes_ob3`
  oracle); the behavioural red lines are `red-p05-slow2.log`'s, run before any implementation.

### Commit (2) — the V1 LO-1 correction (`C1_SOURCE_BASE`)

The Step-0 check found the inversion on the base (the tracer's output under "The Step-0 lock-order check"); the
recorded ruling (`DECISIONS.md` 29 Nov ~02:30Z; the note §14 "Opus rulings") makes **this commit the correction**.

- **The edit** — `S/references/identity_lock.py` only, three hunks inside `create_lock` (base `:102`–`:273`):
  ONE id-ordered statement right after the season row locks the season's whole episode set — the approved episode
  itself and its later episodes that carry no lock yet (`AND (id = %s OR (episode_number > 1 AND identity_lock_id IS
  NULL)) … ORDER BY id FOR UPDATE`) — **before** the K4 member prelock on `reference_versions`; the stamp at the end
  reads the rows that statement locked (`stamped = [row for row in episode_set if episode_number > 1]`). Which rows
  are stamped does not move: the later episodes, never the approved episode. Two statement moves on one function.
- **Red** (`f61ed42`, `/tmp/claude-0/c1-logs/step0-lock-order-red.log`, `2 failed in 14.41s`; the tests alone are on
  `wip/c1-p0.5-red` `eae7a49`), `tests/unit/references/test_v1_create_lock_order.py`:
  - `::test_the_real_v1_approval_is_clean_under_the_ranked_c_tail` — `lock_tracer.LockOrderViolation: lock-order
    violation [LO-1] in identity_lock.IdentityLocks.create_lock <- … <- World.approve_episode: episodes (rank (4, 1))
    acquired while reference_versions (rank (4, 6)) is held` (statement and held set verbatim above);
  - `::test_create_lock_takes_the_seasons_episode_set_in_id_order_before_the_member_prelock` — the same violation
    on the real two-later-episode approval.
- **Green:** the same two cases on the corrected tree → `2 passed in 10.55s`: the real episode-one approval with a
  second episode is clean under the **enforce-mode** tracer with all seven C-tail ranks enabled (test-side until
  P13 registers them); and `create_lock`'s own lock sequence is ONE `episodes` statement (`ORDER BY id FOR UPDATE`,
  both halves of the set), then the member prelock, no episode row after a member row; the two later episodes are
  stamped, the source never.
- **Re-run, STRICTER than the brief asks** — with the seven C-tail ranks set test-side (`-p c1_ctail_plugin`, a
  scratch plugin never committed; an early look at what P13's registration does to every V1 and B path):

| Batch | Result |
|---|---|
| `tests/unit/references` (the whole lane, the K4 race included) | `70 passed in 134.71s (0:02:14)` |
| `tests/integration/v3/test_lock_order.py` + `test_v3_story_lock_decisions.py` + `tests/integration/validation/test_at03_identity_lock.py` + `tests/unit/test_lock_tracer.py` | `114 passed in 908.93s (0:15:08)` |
| `tests/integration/pipeline` (the ffmpeg renders included) | `53 passed in 687.79s (0:11:27)` |

No other LO-1 or LO-5 violation showed on any V1 or B path with the C tail ranked.

- **Gates (their own lines):** `make lint` → `All checks passed!` / `825 files already formatted`. No migration, no
  contract, no generated file moved (`make contracts-check` does not read this change: `146 / 118 / 190`, unchanged
  from the base's line).
- **Anchor drift this commit makes in `S/references/identity_lock.py`** (recorded in the note's build log): every
  brief anchor after `:114` moves by ten lines — the K4 prelock `:171-175` → `:183-188`, the lock insert `:204-233`
  → `:216-245`, the member loop's `LOCKED` updates `:234-246` → `:246-258`, the stamp `:260-264` → `:272-281` (the
  statement itself now at `:123-130`), `current_lock_row :297` → `:307`, `members :318` → `:328`,
  `broken_member_keys :327` → `:337`, `mark_reviewed :345` → `:355`.

## Step 0

### Bases and the tail

| Fact | Value |
|---|---|
| `git rev-parse HEAD` at start | `f61ed42717f60e43541de1c9e6011d4468bb4c56` |
| `feat/b6-tabs` | the same SHA (the launcher's base is the shipped head) |
| The migration tail | `0084_v3_lock_approval_provenance.sql`; nothing past 0084 under `microdrama/migrations` |
| The venv symlink | present (`microdrama/.venv` → `/root/AIVORA/drama-box/microdrama/.venv`) |
| `make contracts-check` at the base | `contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK` |

### The ruling status of OR-1..OR-6 (Step 0, item 2) — ALL RULED

`DECISIONS.md` `:818-822` (29 Nov 2026 ~02:30Z, Opus, operator full autonomy) and the note's §14 "Opus rulings"
(`C1-design-note.md:1210-1227`:

| Item | Ruling | What C1 builds |
|---|---|---|
| OR-1 | **A** (`DECISIONS.md:821`) | `v3_cast_documents`'s DDL rides in the C-1 file (0085), ahead of `cast_pick_items` — the brief's default; no eighth file |
| OR-2 | **A** (`DECISIONS.md:821`) | C1 builds neither CD3 nor CD4 and pins both absent, naming C9 and C3 |
| OR-3 | **A** (`DECISIONS.md:821`) | no `CONTRACT_VERSION` bump; `test_version_file` unedited |
| **OR-4** | **B** (`DECISIONS.md:821`; note `:1215-1217`) | **differs from the brief's default:** 0086 carries `vote_seq bigint NOT NULL`, `CHECK (vote_seq >= 1)`, `UNIQUE (pick_id, vote_seq)`; P2's DDL case proves the unique and the floor, and **a frozen-clock case (two votes, one instant — the later `vote_seq` is the greater)**; `CastPickVoteV3` carries the column |
| OR-5 | **A with (i)** (`DECISIONS.md:821`) | `basis` a closed CHECK over nine values; `entitlement` jsonb with the three flags |
| OR-6 | **A** (`DECISIONS.md:821`) | nothing beyond the two queue CHECKs |
| **LO-1 prerequisite** | **C1 carries the correction itself** (`DECISIONS.md:822`; note `:1220-1227`) | P0.5 commit (2): `IdentityLocks.create_lock` locks the season's episode set in ID order **before** the member prelock; `C1_SOURCE_BASE` is that commit; the Step-0 check re-runs on it before P1 |

Other defaults this brief names, as ruled:

- **The two B6 findings the fix round left as NEEDS RULING (`DECISIONS.md:840-849`, 1 Dec):**
  `production.py:564`'s worker half — **not in C1** (phase G; a card; `api/worker.py` untouched).
  `demand_list.py:293` — **C1's P0.5 carries `prop_states`** (one optional field, default empty, schema regenerated,
  no version bump, no weakened pin).

### The Step-0 lock-order check (item 4) — the inversion IS on the base

Run: the real episode-one approval (`world.prepared_episode()` + a second episode, `_approve_episode_one`'s
recipe) under the enforce-mode tracer with all seven C-tail ranks enabled **test-side** (a `monkeypatch.setitem`
patch of `lock_tracer.TABLE_RANKS` — the working tree's tracer file is untouched). File:
`microdrama/tests/unit/references/test_v1_create_lock_order.py`. Log:
`/tmp/claude-0/c1-logs/step0-lock-order-red.log` — `2 failed in 14.41s`. The tracer's output, verbatim:

```
lock_tracer.LockOrderViolation: lock-order violation [LO-1] in identity_lock.IdentityLocks.create_lock <- identity_lock.IdentityLockHook.on_recorded <- service.ReviewService._approve <- service.ReviewService._gate2_action <- service.ReviewService.decide_episode.<locals>.<lambda> <- idempotency.IdempotencyService._first_execution <- idempotency.IdempotencyService.execute <- service.ReviewService.decide_episode <- World.approve_episode: episodes (rank (4, 1)) acquired while reference_versions (rank (4, 6)) is held
statement: SELECT id, revision FROM episodes WHERE season_id = %s AND episode_number > 1 AND identity_lock_id IS NULL FOR UPDATE
held: idempotency_records key=None mode=UPDATE waiting=True, seasons key=6dd89381-fd9b-47d9-9649-9970e3ddb97b mode=UPDATE waiting=True, episodes key=4d9d6fe9-6fa7-4983-bb24-0d4ab10ffdee mode=UPDATE waiting=True, reference_versions key=None mode=UPDATE waiting=True
```

Read at the base (`S/references/identity_lock.py`): the K4 member prelock `:171-175`, the later-episode
`FOR UPDATE` `:260-264` (no `ORDER BY`) — the statement, the caller path and the held set are the tracer's above.
**Handling:** the recorded-ruling route — P0.5 commit (2). The held set also shows the review caller holds no season
or episode row before `create_lock` takes its own.

### Anchor drift (Step 0, item 3)

A scripted line check printed every anchored line of the brief's code-surface tables at `f61ed42`
(`/tmp/claude-0/c1-logs/anchors_step0.py` → `anchors_step0.txt`, 420 lines). **Every `file:line` anchor of the
brief's tables holds exactly**, including the B5/B6 sites the brief flagged as likely to move
(`S/story_v3/story_lock.py` `:92`, `:96`, `:578-628`; `X/integration/v3/test_v3_story_lock_decisions.py` `:408`,
`:1012`, `:1263`; the applied-head sites; `test_b_t5_planning_role.py:258`). Three **symbol** anchors drifted —
B5's fix round and B6 moved them:

| Brief / note says | Is at `f61ed42` | What it is |
|---|---|---|
| `S/story_v3/finalization.py:642` (`resolve_approved_story_lock`) | `:690` | the approved-binding resolver |
| `X/integration/v3/b5_support.py:1241` (`register_casting_stub`) | `:1367` | B5's offline casting stub |
| `X/integration/v3/b5_support.py:1234` (`CD7`) | `:1105` (`approve_setup` — the helper the CD7 case drives) | — |

The note is fixed for these (listed under "Design-note edits").

### B5's and B6's review files (Step 0, item 5)

All six exist and were read: `chains/b5/REVIEW.md` (NO-GO, 8 BLOCKING), `FIX1_FINAL.md` (7 fixed, 1 NEEDS RULING),
`CHECK.md` (NO-GO, 4 BLOCKING); `chains/b6/REVIEW.md` (NO-GO, 10 BLOCKING), `FIX1_FINAL.md` (9 fixed, 1 NEEDS
RULING), `CHECK.md` (NO-GO, 5 BLOCKING). Their lessons on C1's own surfaces are **L35–L57** in the lessons table.

## P1 — migration 0085 (C-1): `v3_cast_documents` and `cast_pick_items`

Commit: `98b17f0`. OR-1 is ruled (A): the document table's DDL rides in this file, ahead of `cast_pick_items` — no
eighth file.

- **The file**, `migrations/0085_v3_cast_documents_and_pick_items.sql`, in 0084's as-shipped shape (header naming
  the package and purpose; the DDL; the guards; the 0031-style DO loop):
  - `v3_cast_documents` — B1's document DDL (`0080:18-55`) with the cast names: `contract_type` CHECK
    `('forecast','wardrobe','voice','cast-lock')`; the four-part schema-version CHECK (`payload ? 'schema_version'`,
    a string, `= '3.0'`); *hash* `content_sha256`; `planning_scope_id uuid NOT NULL` with **no FK** (rule 1);
    `valid_until > valid_from`; `PRIMARY KEY (contract_type, record_id, version)`; the partial unique index
    `v3_cast_documents_one_current ON (contract_type, record_id) WHERE current`;
    `v3_cast_documents_identity_immutable BEFORE UPDATE` (`md_immutable_columns` over every column but `current`);
    `v3_cast_documents_no_delete BEFORE DELETE`; the DO loop (TRUNCATE refusal + the integer guard).
  - `cast_pick_items` — the twelve-kind `pick_kind` CHECK; `item_key` 1..200; `target_ref_kind` over the mapping's
    eight-kind image (no `STYLE`); `target_ref_key` 1..500; `cast_pick_items_target_pair_check`
    (`(target_ref_kind IS NULL) = (target_ref_key IS NULL)`); the `selection_mode` CHECK and
    `cast_pick_items_selection_mode_pick_kind_check` (phase-C §3's class table); `parent_pick_id REFERENCES
    cast_pick_items(id)`; `UNIQUE (season_id, demand_id, pick_kind, item_key)`; `season_id REFERENCES seasons(id)`;
    no FK on `extension_id` or `demand_id` (rule 1); `cast_pick_items_append_only BEFORE UPDATE OR DELETE`; the DO
    loop. No `revision`/`updated_at` (append-only; not-required is computed at read time).
- **Shared test files edited (strictly additive):** `X/integration/persistence/test_migrations.py` — `EXPECTED_TABLES`
  +`v3_cast_documents`, `cast_pick_items` under `# C1 (0085-0089)`; the ten applied-version lists, the two head
  asserts, the two checksum filters and B1's populated-upgrade head assert gain `"0085"`; **B5's upgrade case
  target-pinned** [c1] (`migrate(dsn, target="0084") == ["0084"]`; `APPLIED` through 0084 and `PENDING` after it;
  `EXPECTED_TABLES - ALL_C1_TABLES <= _tables(dsn)` and no C1 table yet — its list is not extended); a new
  `# --- C1 (0085)` section. `X/integration/persistence/test_season_owner_migration.py` and
  `test_t045_finality_migration.py` — their applied-head lists gain the number.
  `X/integration/v3/test_b_t5_planning_role.py` — the tail pin widens to six file names.
- **Red** (a pristine export of `7d007c0` at `/tmp/claude-0/c1-basetemp/base-p1`, the final test files copied in;
  `/tmp/claude-0/c1-logs/p1-red.log`, `3 failed, 24 deselected in 10.02s`; the test files alone on
  `wip/c1-p1-red` `663b14e`), in `X/integration/persistence/test_migrations.py`:
  - `::test_c1_0085_populated_v1_v2_upgrade` — `AssertionError: assert [] == ['0085']` (the base's migrator has
    no such file);
  - `::test_c1_0085_v3_cast_documents_ddl_guards` — `psycopg.errors.UndefinedTable: relation "v3_cast_documents"
    does not exist`;
  - `::test_c1_0085_cast_pick_items_ddl_guards` — `psycopg.errors.UndefinedTable: relation "cast_pick_items" does
    not exist`.
- **Green:** the three → `3 passed in 10.52s` (`p1-new`). **Re-run:** the whole `tests/integration/persistence` →
  `172 passed in 156.59s (0:02:36)` (`p1-persist`); `X/integration/v3/test_b_t5_planning_role.py` → `15 passed in
  59.92s` (`p1-role`). `make lint` → `All checks passed!` / `825 files already formatted`. `make contracts-check`
  does not move (146 / 118 / 190 — the base's own line, re-read at P8).
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0085_populated_v1_v2_upgrade` — B5's seed on a database migrated to **0084** (a V1 season with its
    Gate-1 approval, two episodes, a job, three V2 documents through the committed V2 builders);
    `migrate(dsn, target="0085") == ["0085"]`; every pre-existing row byte-identical over the pre-existing columns
    (`SELECT *` of every table, projected); the 0001–0084 checksums unchanged; the V2 documents re-validated with
    byte-identical hashes; `status` `APPLIED` through 0085 and `PENDING` after; the table set of 0085 (the two new
    tables present and empty, the later C1 tables absent).
  - `test_c1_0085_v3_cast_documents_ddl_guards` — the positive insert; each of the nine frozen columns refuses
    UPDATE while `current` flips; the schema-version CHECK's five bad payloads (a missing key, a JSON null, a
    non-string, a wrong value, a non-object); the slug allowlist (each of B1's ten story slugs, three unknown ones
    refused; the four cast slugs accepted); the version floor, the hash shape (both cases), the validity window, the
    PK; **the partial unique index** (a second *current* row for one record → `UniqueViolation`; read back from
    `pg_indexes` as `… WHERE current`, and absent from `pg_constraint`); DELETE and TRUNCATE refused; a fractional
    JSON number inside `payload` refused (`CheckViolation`) and the same value as a JSON string accepted [c1];
    the four triggers' catalog facts (name, enabled `O`, function, `tgtype`).
  - `test_c1_0085_cast_pick_items_ddl_guards` — the positive insert; all twelve kinds in their two classes
    admitted; a thirteenth kind (`THUMBNAIL`), a padded kind, a `selection_mode` that contradicts its kind (both
    directions), an unknown mode, `STYLE` and `THUMBNAIL` as a target kind, a half-set target pair (both halves),
    an empty / 201-char `item_key`, a 501-char key, the `parent_pick_id` FK to a missing item, the
    `UNIQUE (season_id, demand_id, pick_kind, item_key)` key — each refused with the server's SQLSTATE class
    through raw psycopg; a parent and its child (the closure's only edge) accepted; UPDATE, DELETE, TRUNCATE
    refused; the catalog types (no JSONB and no integer-family column on this table [c1]).
- **First-run corrections to the staged cases** (test bugs, fixed before the implementation was touched): the
  upgrade helper returned an empty list per table for "columns the upgrade added" (it now names only tables that
  gained a column), and `pg_indexes.indexdef` prints the partial clause as `WHERE current` (no parentheses).

## P2 — migration 0086 (C-2): `cast_pick_votes`

Commit: `918ea11`. **OR-4 is ruled (B)** (`DECISIONS.md` 29 Nov; the note §14 "Opus rulings"): the file carries
`vote_seq bigint NOT NULL`, `CHECK (vote_seq >= 1)` and `UNIQUE (pick_id, vote_seq)` — the critique's form [c3].

- **The file**, `migrations/0086_v3_cast_pick_votes.sql`: `pick_id uuid NOT NULL REFERENCES cast_pick_items(id)`;
  `candidate_kind` CHECK `('REFERENCE_VERSION','CATALOG_ENTRY')` — no `ASSET` (CD8 reserves it for F);
  **`candidate_id text NOT NULL`** [c3] with `cast_pick_votes_candidate_id_check` over the three forms: canonical
  UUID text for `REFERENCE_VERSION`; for `CATALOG_ENTRY` canonical UUID text or exactly `'other:' || id::text`
  (the tag naming THIS row's own id) — no FK (polymorphic); `note` nullable; `human_session_id uuid NOT NULL
  REFERENCES human_sessions(id)`; `vote_seq`; `created_at`; `cast_pick_votes_append_only BEFORE UPDATE OR
  DELETE`; the DO loop.
- **Shared test files edited (strictly additive):** `EXPECTED_TABLES` +`cast_pick_votes`; every applied-head site
  gains `"0086"` (`X/integration/persistence/test_migrations.py` 11 whole-line + 4 inline,
  `test_season_owner_migration.py` 1, `test_t045_finality_migration.py` 2); the tail pin widens to seven names; a
  new `# --- C1 (0086)` section. B5's target-pinned case is untouched by this package.
- **Red** (a pristine export of `98b17f0`, the final test files copied in; `/tmp/claude-0/c1-logs/p2-red.log`,
  `2 failed, 27 deselected in 8.73s`; the test files alone on `wip/c1-p2-red` `101dbba`):
  - `::test_c1_0086_populated_v1_v2_upgrade` — `AssertionError: assert [] == ['0086']`;
  - `::test_c1_0086_cast_pick_votes_ddl_guards` — `psycopg.errors.UndefinedTable: relation "cast_pick_votes" does
    not exist`.
- **Green and re-run** (the committed tree; `chain2.sh p2`, stop-on-failure):
  - the two new cases → `2 passed, 27 deselected in 8.51s` (`p2-new`);
  - the whole `tests/integration/persistence` → `174 passed in 163.27s (0:02:43)` (`p2-persist`) — the first run
    of this chain caught the helper bug below as a red in **P1's** upgrade case (`1 failed, 173 passed`);
  - `X/integration/v3/test_b_t5_planning_role.py` → `15 passed in 56.48s` (`p2-role`);
  - `make lint` → `All checks passed!` / `825 files already formatted`.
- **What the cases prove (C-T1 a, d; OR-4 B):**
  - `test_c1_0086_populated_v1_v2_upgrade` — from a populated **0085** database, `migrate(dsn, target="0086") ==
    ["0086"]`; rows byte-identical over the pre-existing columns; the 0001–0085 checksums unchanged; the V2
    documents re-validated; `APPLIED` through 0086, `PENDING` after; `cast_pick_votes` present and empty; the
    tables from 0087 on absent while 0085's two stand.
  - `test_c1_0086_cast_pick_votes_ddl_guards` — the positive insert; `candidate_kind` `ASSET` (F's) and
    `REFERENCE` refused, the two accepted; **the three `candidate_id` forms**: canonical UUID text accepted for
    `REFERENCE_VERSION`; for `CATALOG_ENTRY` canonical UUID text accepted and exactly `other:<its own id>`
    accepted; refused — the tag under `REFERENCE_VERSION`, a tag naming **another** vote (`other:<another id>`),
    malformed tags (`OTHER:…`, a trailing space, a truncated id, `other:`), a non-canonical UUID text (upper case,
    no hyphens, a truncated one); **OR-4 (B):** `vote_seq` 0 and −1 refused (the floor), `UNIQUE (pick_id,
    vote_seq)` refuses a second vote at a taken sequence, and **a frozen clock** — two votes at ONE `created_at`
    are told apart by their sequence: `ORDER BY vote_seq DESC LIMIT 1` answers the later vote while
    `count(DISTINCT created_at)` is 1; the `pick_id` FK to a missing item; `human_session_id` NOT NULL and its
    FK; UPDATE, DELETE and TRUNCATE refused; the catalog types (`vote_seq` is `bigint`; no JSONB column).
- **A correction to the shared upgrade helper** (a test bug, caught by this package's red run before the
  implementation was touched): its pre-migration assertion required NO C1 table to exist yet — true for 0085 only;
  from 0086 on it requires the tables created through the previous number to stand and none from the file being
  applied.

## P3 — migration 0087 (C-4): `botnoi_voice_catalog`

Commit: `2728217`.

- **The file** (`migrations/0087_*.sql`), in 0084's as-shipped shape:
  `botnoi_voice_catalog` — global (no season): `source` CHECK `('api_v1','api_v2','operator_csv')`; `voice_name`
  1..200; `speaker_id` nullable (operator rows); `gender`, `age_group` NOT NULL 1..40 with **no vocabulary CHECK**
  (phase-C enumerates only `source` and `voice_kind`); `accent`, `style_notes` nullable; `has_v4` boolean nullable
  (NULL = unconfirmed); `voice_kind` CHECK `('cast','api','community')`; `last_verified timestamptz NOT NULL`;
  `raw jsonb NOT NULL` object (rule 3: every CSV cell a JSON string); the mutable-row convention
  (`created_at`, `updated_at`, `revision >= 0`); **`UNIQUE NULLS NOT DISTINCT (source, voice_name, speaker_id)`** —
  the first use in `M/` (PostgreSQL 15+; this host's server is 16) [c2]; `botnoi_voice_catalog_no_delete BEFORE
  DELETE` (never a delete; UPDATE stays legal — `update_with_revision` is the writers' convention, C6's); the DO
  loop.
- **Shared test files edited (strictly additive):** `applied 0087: tables ['botnoi_voice_catalog']` — `applied 0087: tables ['botnoi_voice_catalog']; test_migrations.py sites 11 whole-line + 4 inline (and B5's pin: True); season_owner 1; t045 2; fragment 190 lines; tail pin + 0087_v3_botnoi_voice_catalog.sql`; B5's
  target-pinned case (`migrate(dsn, target="0084")`) is untouched by this package; the planning-role tail pin
  widens by one.
- **Red** (a pristine export of `HEAD` with the final test files copied in;
  `/tmp/claude-0/c1-logs/p3-red.log` — `rc=1 seconds=13 :: 2 failed, 29 deselected in 8.96s`; the test files alone on `wip wip/c1-p3-red = 8856a148c7fad2a6269d68f4161e4f72c4133513 ( 4 files changed, 247 insertions(+), 5 deletions(-))`), in
  `X/integration/persistence/test_migrations.py`:
    - `test_c1_0087_populated_v1_v2_upgrade` — `E       AssertionError: assert [] == ['0087']`
    - `test_c1_0087_botnoi_voice_catalog_ddl_guards` — `E           psycopg.errors.UndefinedTable: relation "botnoi_voice_catalog" does not exist`
- **Green and re-run** (the committed tree; `chain2.sh p3`, stop-on-failure):
  - `p3-new` → `2 passed, 29 deselected in 8.49s`
  - `p3-persist` → `176 passed in 171.82s (0:02:51)`
  - `p3-role` → `15 passed in 59.08s`
  - `make lint` → `.venv/bin/python -m ruff format --check src tests tools / 825 files already formatted`.
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0087_populated_v1_v2_upgrade` — from a populated **0086** database, `migrate(dsn, target="0087") ==
    ["0087"]`; rows byte-identical over the pre-existing columns; the 0001–0086 checksums unchanged; the V2
    documents re-validated; `APPLIED` through 0087, `PENDING` after; `botnoi_voice_catalog` present and empty.
  - `test_c1_0087_botnoi_voice_catalog_ddl_guards` — the positive insert; the `source` and `voice_kind` CHECKs
    (a ninth source, a wrong case, NULL, a fourth kind; each of the three sources × three kinds accepted); the
    length rules; **the null-safe unique** [c2]: two `operator_csv` rows with one name and a NULL speaker →
    `UniqueViolation`; two names → both accepted; one name under two sources → both accepted; **the accepted
    catalogue merge**: an `api_v1` row and an `operator_csv` row sharing a name and a speaker id → both accepted,
    and the operator row is asserted byte-identical (`SELECT *`) after the API row is inserted; the same
    `(source, name, speaker)` twice under one API source → `UniqueViolation` (and under the operator source with
    a non-NULL speaker); UPDATE allowed (`last_verified` and `has_v4` move, `revision` + 1) while DELETE and
    TRUNCATE are refused; a fractional JSON number inside `raw` → `CheckViolation` and the same cell as the
    string `"1.0"` accepted (fact 18); the catalog types (`raw` jsonb, `revision` integer) and the three triggers.

## P4 — migration 0088 (C-5): `provenance_records`

Commit: `2628720`.

- **The file** (`migrations/0088_*.sql`), in 0084's as-shipped shape:
  `provenance_records` — append-only: `subject_kind` CHECK over the seven values
  (`ASSET`,`METHOD`,`DETECTOR_WEIGHTS`,`FONT`,`VOICE`,`SFX_ROUTE`,`MUSIC_JOB`); `subject_ref` 1..500; **`basis`
  a closed CHECK over OR-5 (A)'s nine values** — the five bases phase-C §9 names
  (`OPERATOR_ATTESTED`,`LICENSED`,`INTERNAL_METHOD_CREDITED`,`SUBSCRIPTION_TERMS`,`REUSE_WITH_LINEAGE`) and the
  V1 `Provenance` enum (`FAKE_SYNTHETIC`,`LIVE_PROVIDER`,`DERIVED_LOCAL`,`ORIGINAL_FIXTURE`; `LICENSED` is in
  both); `basis_version integer NOT NULL CHECK (>= 1)`; `entitlement jsonb NOT NULL` object (OR-5 (i)); every
  other field nullable at the DDL — which fields a subject kind must carry is CAST LOCK's completeness rule
  (C9's), never a second CHECK; *hash* `prompt_hash`, `license_hash`; `seed bigint CHECK (>= 0)`; `evidence jsonb
  NOT NULL DEFAULT '[]'` array (`rights_registry.evidence`'s shape); `UNIQUE (subject_kind, subject_ref,
  basis_version)`; `provenance_records_append_only BEFORE UPDATE OR DELETE`; the DO loop.
- **Shared test files edited (strictly additive):** `applied 0088: tables ['provenance_records']` — `applied 0088: tables ['provenance_records']; test_migrations.py sites 13 whole-line + 2 inline (and B5's pin: True); season_owner 1; t045 2; fragment 201 lines; tail pin + 0088_v3_provenance_records.sql`; B5's
  target-pinned case (`migrate(dsn, target="0084")`) is untouched by this package; the planning-role tail pin
  widens by one.
- **Red** (a pristine export of `HEAD` with the final test files copied in;
  `/tmp/claude-0/c1-logs/p4-red.log` — `rc=1 seconds=13 :: 2 failed, 31 deselected in 8.72s`; the test files alone on `wip wip/c1-p4-red = 06b41b62db5a4739f0088b84dbde37d8467ec56f ( 4 files changed, 236 insertions(+), 3 deletions(-))`), in
  `X/integration/persistence/test_migrations.py`:
    - `test_c1_0088_populated_v1_v2_upgrade` — `E       AssertionError: assert [] == ['0088']`
    - `test_c1_0088_provenance_records_ddl_guards` — `E           psycopg.errors.UndefinedTable: relation "provenance_records" does not exist`
- **Green and re-run** (the committed tree; `chain2.sh p4`, stop-on-failure):
  - `p4-new` → `2 passed, 31 deselected in 8.57s`
  - `p4-persist` → `178 passed in 173.52s (0:02:53)`
  - `p4-role` → `15 passed in 60.18s (0:01:00)`
  - `make lint` → `.venv/bin/python -m ruff format --check src tests tools / 825 files already formatted`.
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0088_populated_v1_v2_upgrade` — from a populated **0087** database, `migrate(dsn, target="0088") ==
    ["0088"]`; rows byte-identical over the pre-existing columns; the 0001–0087 checksums unchanged; the V2
    documents re-validated; `APPLIED` through 0088, `PENDING` after; `provenance_records` present and empty.
  - `test_c1_0088_provenance_records_ddl_guards` — the positive insert; the `subject_kind` CHECK (the seven
    accepted, an eighth refused); the `basis` CHECK over the nine values (each accepted — and the test asserts the
    V1 `Provenance` enum is a subset of them — a tenth refused); the `entitlement` object CHECK (an array, a
    string, NULL refused) and `evidence`'s array CHECK; both hash shapes (lower-case only); the two floors
    (`basis_version`, `seed`); the `subject_ref` length; every nullable field set at the floors;
    `UNIQUE (subject_kind, subject_ref, basis_version)` (another basis of one subject and another version
    accepted); a fractional JSON number inside `entitlement` and inside `evidence` → `CheckViolation`, the same
    value as a JSON string accepted [c1]; UPDATE, DELETE, TRUNCATE refused; the catalog types (`basis_version`
    integer, `seed` bigint) and the three triggers.

## P5 — migration 0089 (C-6): `voice_uploads`

Commit: `79d6551`.

- **The file** (`migrations/0089_*.sql`), in 0084's as-shipped shape:
  `voice_uploads` — `season_id REFERENCES seasons(id)`; `character_demand_id` NOT NULL, **no FK** (rule 1); `slot`
  CHECK `('neutral')`; `state` CHECK over the five values
  (`QUARANTINED`,`REJECTED`,`NORMALISED`,`REGISTERED`,`SUPERSEDED`); `idempotency_key text NOT NULL UNIQUE`;
  `expected_content_revision integer NOT NULL CHECK (>= 0)`; `object_key`; *hash* `source_sha256 NOT NULL`;
  *hash* `normalised_sha256` nullable; `rejection_reason` nullable; `checks` and `attestations` jsonb objects in
  **separate** columns; `asset_id REFERENCES assets(id)` nullable; **`audition_vote_id uuid NOT NULL REFERENCES
  cast_pick_votes(id)`** (the immutable audition binding, PC-4); `catalogue_entry_id REFERENCES
  botnoi_voice_catalog(id)` nullable (NULL for an "other" audition, PC5-3); the mutable-row convention;
  `voice_uploads_binding_immutable BEFORE UPDATE` (`md_immutable_columns` over the ten "yes" columns of §2.5 —
  `created_at` included); `voice_uploads_no_delete BEFORE DELETE`; the DO loop.
- **Shared test files edited (strictly additive):** `applied 0089: tables ['voice_uploads']` — `applied 0089: tables ['voice_uploads']; test_migrations.py sites 13 whole-line + 2 inline (and B5's pin: True); season_owner 1; t045 2; fragment 258 lines; tail pin + 0089_v3_voice_uploads.sql`; B5's
  target-pinned case (`migrate(dsn, target="0084")`) is untouched by this package; the planning-role tail pin
  widens by one.
- **Red** (a pristine export of `HEAD` with the final test files copied in;
  `/tmp/claude-0/c1-logs/p5-red.log` — `rc=1 seconds=12 :: 2 failed, 33 deselected in 8.49s`; the test files alone on `wip wip/c1-p5-red = 82476d228863ca5929f898db62a4d59df97436ed ( 4 files changed, 306 insertions(+), 3 deletions(-))`), in
  `X/integration/persistence/test_migrations.py`:
    - `test_c1_0089_populated_v1_v2_upgrade` — `E       AssertionError: assert [] == ['0089']`
    - `test_c1_0089_voice_uploads_ddl_guards` — `E           psycopg.errors.UndefinedTable: relation "voice_uploads" does not exist`
- **Green and re-run** (the committed tree; `chain2.sh p5`, stop-on-failure):
  - `p5-new` → `2 passed, 33 deselected in 8.55s`
  - `p5-persist` → `180 passed in 191.99s (0:03:11)`
  - `p5-role` → `15 passed in 55.38s`
  - `make lint` → `.venv/bin/python -m ruff format --check src tests tools / 825 files already formatted`.
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0089_populated_v1_v2_upgrade` — from a populated **0088** database, `migrate(dsn, target="0089") ==
    ["0089"]`; rows byte-identical over the pre-existing columns; the 0001–0088 checksums unchanged; the V2
    documents re-validated; `APPLIED` through 0089, `PENDING` after; `voice_uploads` present and empty — and,
    0089 being the last file that creates a table, all six C1 tables stand.
  - `test_c1_0089_voice_uploads_ddl_guards` — the positive insert (a pick item, its `CATALOG_ENTRY` vote and a
    catalogue row built first as the FK parents); the `slot` and `state` CHECKs; the `idempotency_key` UNIQUE;
    **each FK to a missing parent** (`season_id`, `audition_vote_id`, `catalogue_entry_id`, `asset_id`), each
    case naming a different existing or missing parent (PostgreSQL inserts into the unique index before its FK
    triggers run); `audition_vote_id` NOT NULL; **each frozen column refuses UPDATE while `state` moves** (the
    mutable columns move: `state`, `normalised_sha256`, `rejection_reason`, `checks`, `attestations`,
    `asset_id`, `updated_at`, `revision`); DELETE and TRUNCATE refused (a QUARANTINED row survives a restart);
    a fractional JSON number inside `checks` and inside `attestations` → `CheckViolation`, the same value as a
    JSON string accepted [c1]; the integer columns' catalog types.

## P6 — migration 0090 (C-7): the relaxation + the guards

Commit: `66e1ba6`.

- **The file** (`migrations/0090_*.sql`), in 0084's as-shipped shape:
  four parts in one file (`0090_v3_cast_lock_relaxation.sql`) — the discriminator is `seasons.workflow_version`
  (A1's 0028: `v1`/`v3`, immutable); no `schema_version` column is involved:
  - **(a) the relaxation** — `identity_locks.source_episode_id` and `.release_package_hash` `DROP NOT NULL`;
  - **(b) the CHECK growth** — `reference_versions.ref_kind` and `identity_lock_assets.asset_kind` drop their
    inline CHECKs and regain one each over **nine** kinds (the five V1 kinds plus `PROP`, `EXTRAS_LOOK`,
    `MUSIC_LIB`, `SFX_LIB`; `STYLE` stays admitted and C never writes it);
  - **(d) the per-candidate columns** — `reference_versions.cast_parent_reference_version_id uuid` (no FK: C3's
    collector inserts after its job lock, and a self-FK's key-share on a rank-4 row could wait there) and
    `cast_invalidation_generation integer CHECK (>= 0)`, both nullable, frozen by
    `reference_versions_cast_binding_immutable BEFORE UPDATE`;
  - **(c) the version-aware guards** — three `BEFORE INSERT OR UPDATE … FOR EACH ROW` triggers in the repo's
    cross-row idiom, each raising `ERRCODE = 'check_violation'`: `reference_versions_v1_kind_guard` (a `v1`
    season: one of the five kinds **and** both part-(d) columns NULL); `identity_locks_v1_shape_guard` (a `v1`
    season: both relaxed columns NOT NULL — exactly the two NOT NULLs part (a) dropped; a `v3` season: `body`
    carries a `cast_lock` object with `record_id`, `version`, `content_sha256`); `identity_lock_assets_v1_kind_guard`
    (through the lock's season **and the referenced version's season** [c4]: in both arms the two resolve to the
    same workflow version — a mixed-workflow pair is refused; a `v1` lock's member carries one of the five kinds).
    None is deferrable, so a violating row never exists inside a transaction. No DO loop (no new table).
- **Shared test files edited (strictly additive):** `applied 0090: tables ['-']` — `applied 0090: tables ['-']; test_migrations.py sites 15 whole-line + 0 inline (and B5's pin: True); season_owner 1; t045 2; fragment 377 lines; tail pin + 0090_v3_cast_lock_relaxation.sql`; B5's
  target-pinned case (`migrate(dsn, target="0084")`) is untouched by this package; the planning-role tail pin
  widens by one.
- **Red** (a pristine export of `HEAD` with the final test files copied in;
  `/tmp/claude-0/c1-logs/p6-red.log` — `rc=1 seconds=29 :: 6 failed, 1 passed, 35 deselected in 25.00s`; the test files alone on `wip wip/c1-p6-red = d6d78622cf10f5216e58adf0b7f8cbdb2f01d054 ( 4 files changed, 419 insertions(+), 1 deletion(-))`), in
  `X/integration/persistence/test_migrations.py`:
    - `test_c1_0090_populated_v1_v2_upgrade` — `E       AssertionError: assert [] == ['0090']`
    - `test_c1_0090_v1_lock_shape_is_still_required` — `E               AssertionError: ('source_episode_id', NotNullViolation('null value in column "source_episode_id" of relation "identity_locks" violates...aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
    - `test_c1_0090_the_nine_kinds_are_admitted_on_a_v3_season` — `E               assert False`
    - `test_c1_0090_a_mixed_workflow_membership_is_refused` — `E           psycopg.errors.CheckViolation: new row for relation "reference_versions" violates check constraint "reference_versions_ref_kind_check"`
    - `test_c1_0090_v3_relaxes_and_requires_the_cast_lock_ref` — `E           psycopg.errors.CheckViolation: new row for relation "reference_versions" violates check constraint "reference_versions_ref_kind_check"`
    - `test_c1_0090_candidate_binding_columns_are_immutable` — `E           psycopg.errors.NotNullViolation: null value in column "source_episode_id" of relation "identity_locks" violates not-null constraint`
- **Green and re-run** (the committed tree; `chain2.sh p6`, stop-on-failure):
  - `p6-new` → `7 passed, 35 deselected in 25.93s`
  - `p6-persist` → `187 passed in 226.70s (0:03:46)`
  - `p6-role` → `15 passed in 58.08s`
  - `p6-ref` → `70 passed in 136.98s (0:02:16)`
  - `p6-pipe` → `53 passed in 683.21s (0:11:23)`
  - `make lint` → `.venv/bin/python -m ruff format --check src tests tools / 825 files already formatted`.
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0090_populated_v1_v2_upgrade` — a populated **0089** database **with V1 lock, member and reference
    rows created through the real episode-one approval** (the references lane's `World` over its own `Database`
    on the DSN — the import idiom of fact 7, not direct SQL); `migrate(dsn, target="0090") == ["0090"]`; every
    pre-existing row byte-identical over the pre-existing columns; **the two new `reference_versions` columns
    NULL on every pre-existing row** (`count(*) FILTER (WHERE … IS NOT NULL)` = 0 against the row count); the
    0001–0089 checksums unchanged; the V2 documents re-validated; `APPLIED` through 0090, `PENDING` after; the
    table set unchanged (0090 creates none); **`ReferencesService.current_lock(season)` answers the same
    `LockView` before and after** — the relaxation moves no V1 reader (C-T1 f).
  - `test_c1_0090_v1_lock_shape_is_still_required` — raw psycopg [c1]: for a `v1` season a lock row with
    `source_episode_id` NULL → `psycopg.errors.CheckViolation` (SQLSTATE `23514`), with `release_package_hash`
    NULL → the same, both NULL → the same, both set → accepted; and the catalog fact the rule rests on: both
    columns are now nullable (`is_nullable = 'YES'`) — the trigger, no longer a NOT NULL constraint, carries the
    V1 rule (**C-T1 b**).
  - `test_c1_0090_v1_kinds_are_still_five` — raw psycopg: on a `v1` season each of `PROP`, `EXTRAS_LOOK`,
    `MUSIC_LIB`, `SFX_LIB` is refused on a `reference_versions` row and on an `identity_lock_assets` row
    (`23514`), the five accepted on both (**C-T1 c**).
  - `test_c1_0090_the_nine_kinds_are_admitted_on_a_v3_season` — on a `v3` season all nine accepted on both
    tables, **`STYLE` included** [c11] (the typed builder cannot produce it: this case alone proves the
    compatibility value, at the SQL boundary).
  - `test_c1_0090_a_mixed_workflow_membership_is_refused` [c4] — by direct SQL: a V1 lock over a V3 season's
    reference, and the reverse, are each `23514` naming one workflow version; a same-workflow pair is accepted on
    each side.
  - `test_c1_0090_v3_relaxes_and_requires_the_cast_lock_ref` — on a `v3` season a lock row with both relaxed
    columns NULL is accepted **with** a `cast_lock` object carrying the three members, and refused without it (no
    key; not an object — a string, a list, a number, JSON NULL; an empty object; a missing member; a null member);
    the three triggers' catalog facts (name, enabled `O`, function, `BEFORE`, `INSERT | UPDATE`).
  - `test_c1_0090_candidate_binding_columns_are_immutable` — a row written with both columns set refuses an UPDATE
    of either (`… is immutable`, `23514`); a negative generation is refused at INSERT; a `v1` season's row with
    either column set is refused at INSERT and one with neither is accepted.

## P7 — migration 0091 (C-8)

Commit: `691ec42`.

- **The file** (`migrations/0091_*.sql`), in 0084's as-shipped shape:
  `0091_v3_cast_queue_lanes.sql` — catalog operations only: `jobs` and `reservations`, the only two `queue` CHECKs
  in `M/` (`0001:77`, `0003:71`), drop their inline CHECKs and regain one each over **six lanes** —
  `production`, `publication`, `community`, `image`, `voice_intake`, `media`; each a superset of the three, so
  every existing row validates. **C1 grows the SQL CHECKs and nothing else of the lanes** (CD1): the Python
  `QueueName`, the budget policy's `_OWNED_CATEGORIES` and the worker set are C3's — `QueueName` is embedded in
  two published V1 schemas and grows under A1's N1R-2 pin. No DO loop (no new table).
- **Shared test files edited (strictly additive):** `applied 0091: tables []` — `applied 0091: tables []; test_migrations.py sites 15 whole-line + 0 inline (and B5's pin: True); season_owner 1; t045 2; fragment 164 lines; tail pin + 0091_v3_cast_queue_lanes.sql`; B5's
  target-pinned case (`migrate(dsn, target="0084")`) is untouched by this package; the planning-role tail pin
  widens by one.
- **Red** (a pristine export of `HEAD` with the final test files copied in;
  `/tmp/claude-0/c1-logs/p7-red.log` — `rc=1 seconds=14 :: 2 failed, 42 deselected in 9.98s`; the test files alone on `wip wip/c1-p7-red = 19cff0b1a37d6b810f2bc055751176f09b8b6519 ( 4 files changed, 190 insertions(+), 1 deletion(-))`), in
  `X/integration/persistence/test_migrations.py`:
    - `test_c1_0091_populated_v1_v2_upgrade` — `E       AssertionError: assert [] == ['0091']`
    - `test_c1_0091_queue_lanes` — `E               AssertionError: ('jobs', "CHECK ((queue = ANY (ARRAY['production'::text, 'publication'::text, 'community'::text])))")`
- **Green and re-run** (the committed tree; `chain2.sh p7`, stop-on-failure):
  - `p7-new` → `2 passed, 42 deselected in 9.04s`
  - `p7-persist` → `189 passed in 225.11s (0:03:45)`
  - `p7-role` → `15 passed in 57.16s`
  - `p7-pipe` → `53 passed in 671.89s (0:11:11)`
  - `make lint` → `.venv/bin/python -m ruff format --check src tests tools / 825 files already formatted`.
- **First-run corrections to the staged cases** (test bugs, fixed before any green was recorded): the
  upgrade case's account helper returned the whole inserted row, not its `id` (the red run of the staged
  draft: `cannot adapt type 'dict'`), and the lanes case compared `GROUP BY queue ORDER BY queue` against the
  vocabulary's order instead of the sorted one (the first green run: `assert [('community', 1), …] ==
  [('production', 1), …]`). The upgrade case also seeds its reservation through the brief's named
  `_seed_v1_reservation` rather than a copy of it.
- **What the cases prove (C-T1 a, d):**
  - `test_c1_0091_populated_v1_v2_upgrade` — a populated **0090** database **with V1 `jobs` and `reservations`
    rows** (a `seed_job` row from the populated seed and a reservation on `production` through
    `_seed_v1_reservation` — the rows whose CHECK the file grows); `migrate(dsn, target="0091") == ["0091"]`; every pre-existing row byte-identical (the
    job and the reservation on `production` included); the 0001–0090 checksums unchanged; the V2 documents
    re-validated; `APPLIED` through 0091 and nothing after it (0091 is C1's last file); the complete table set.
  - `test_c1_0091_queue_lanes` — `pg_get_constraintdef` of `jobs_queue_check` and `reservations_queue_check`
    equals the six-lane vocabulary; a `jobs` row and a `reservations` row on each new lane, inserted by direct SQL,
    are accepted, and a seventh lane is refused by both (`23514`); **`QueueName` has exactly three members and
    `_OWNED_CATEGORIES` exactly those keys** — C3's flip, named in the case (the register's CD1).

## P8 — the `v3_cast` contract family and the contract registration

Commit: `eb144dd` (its tree `f6a9651` is byte-identical to the tree proved on a committed checkout before the
commit — `wip/c1-p8` `e10615e`, a scratch branch never merged).

- **New source — `S/contracts/v3_cast.py`** (the note's §3.3 and §5, as the build log's P8 entry pins them):
  - `CAST_V3_NS = uuid5(NAMESPACE_URL, "https://microdrama.invalid/cast/v3")`; `CAST_V3_SLUGS = ("forecast",
    "wardrobe", "voice", "cast-lock")`; `v3_cast_record_id(slug, planning_scope_id, *key)`;
    `cast_reference_id(season_id, ref_kind, ref_key, version)` and `cast_lock_id(planning_scope_id, version)`
    — the typed builders' identities (§7.2, §7.3), recomputed by the builder and its reader.
  - **The envelope** — `V3CastRecord(V3StoryRecord)`: B1's, imported — its seal, its hash rule and
    `verify_v3_record_hash` are B1's; one abstract member is added, `cast_identity_key()`.
  - **The kinds** — `CastPickKind` (twelve, in §2.1's order) and `CAST_PICK_KINDS`;
    `CastPickSelectionMode` and `CAST_PICK_SELECTION_MODE` (phase-C §3's class table); `CastRefKindV3`
    (nine — `STYLE` admitted, produced by no rule) and `ALL_CAST_REF_KINDS`; `CastPickRefRule` and
    `CAST_PICK_REF_MAPPING` (**`asset_kind` is a data field beside `ref_kind` in every row**);
    `CAST_TARGET_REF_KINDS` (the eight-kind image — the `cast_pick_items.target_ref_kind` CHECK);
    `cast_ref_key(pick_kind, *parts)`; `CastCandidateKind` and `CAST_CANDIDATE_KINDS` (two — no `ASSET`).
  - **The four document records** — `CastForecastV3` (+ `CastImageVolumeV3`, `CastPriceLineV3`,
    `CastCostLinesV3`, `CastCapacityLineV3`, `CastStep04ProposalV3`), `CastWardrobePlanV3` (+ `CastOutfitV3`,
    `CastAppearanceStateV3`, `CastSceneWardrobeV3`, `CastStateEventV3`, `CastPropV3`, `CastPropPickV3`,
    `CastPropSceneStateV3`), `VoiceCastingV3` (+ `VoiceShortlistEntryV3`, `VoiceAuditionV3`,
    `VoiceCastingSheetV3`, `VoiceIdentity`), `CastLockV3` (+ `CastLockPickV3`, `CastLockDerivedV3`,
    `CastLockVoiceV3`, `CastProvenanceBasisRefV3`); `CastReferenceRefV3`, `CastSceneRefV3` — and **only the
    validators the note lists** (§5.2): the forecast's `cost`/`step04` present exactly when `READY` [c10]; the
    wardrobe plan's non-empty interval and distinct `pick_id`s; the voice record's "other"/catalogue audition
    rule, "no casting sheet or upload before an audition", and each shortlist entry's hash = the canonical
    hash of its own payload [c11]; the lock document's **structural** rule only (no duplicate `pick_id`,
    `reference_version_id`, `speaker_demand_id` — `VOICE_NEUTRAL` is C9's exclusion) [c11].
  - **The lock contracts** — `CastLockMemberV3`, `CastLockBodyV3` (validators: a duplicate member, a duplicate
    `(ref_kind, ref_key, version)`), `CastLockViewV3` (the two relaxed fields typed `None`). `IdentityLockView`
    — see "deviations": its runtime alias is `S/cast_v3/locks.py`'s (P11); `v3_cast.py` carries the
    type-checker alias only.
  - **`ProvenanceRecordV3`** with `ProvenanceSubjectKind` (seven), `ProvenanceBasisV3` (OR-5 (A): nine) and
    `ProvenanceEntitlementV3`.
  - **The four row records — module-local, not generated** — `CastPickItemV3`, `CastPickVoteV3` (OR-4 (B):
    `vote_seq`; `candidate_id` text in its three forms [c3]), `BotnoiVoiceCatalogEntryV3` (+ `CastCatalogueSource`,
    `CastVoiceKind`), `VoiceUploadV3` (+ `CastUploadSlot`, `CastUploadState`). The DDL-backed vocabularies are
    constants beside them: `CAST_CATALOGUE_SOURCES`, `CAST_VOICE_KINDS`, `CAST_UPLOAD_SLOTS`,
    `CAST_UPLOAD_STATES`, `PROVENANCE_SUBJECT_KINDS`, `PROVENANCE_BASES` (P12 compares each with its CHECK).
- **The three shared files (strictly additive; "Shared-registry edits"):**
  - `S/contracts/build.py` — the `v3_cast` arm of `_schema_generation`; `valid.update(V3_CAST_VALID_BUILDERS)`;
    the manifest loop (`"v3_cast"` added); `validate()`'s manifest list. `_V1_ENUM_PINS` untouched.
  - `S/contracts/registry.py` — `V3_CAST_CORE_PAYLOADS` (seven) and its `CORE_PAYLOADS.update(...)`, beside
    B1's block.
  - `S/contracts/examples.py` — the `v3_cast` import block; the C1 section (`_v3_cast_record`, seven builders,
    `V3_CAST_VALID_BUILDERS`); seventeen invalid cases appended in `invalid_cases()` — **each invalid document
    is RE-SEALED over its changed content**, so the model's seal check passes and only its named rule refuses
    it (`test_every_invalid_example_is_refused_by_its_own_rule` asserts no seal error beside the named rule).
- **The generated family — `make contracts` wrote new files only** (8 changed paths in all: 3 shared modules
  modified, the new module, 2 test files, and the two new trees):
  `contracts/schemas/v3_cast/{CastForecastV3,CastLockBodyV3,CastLockV3,CastLockViewV3,CastWardrobePlanV3,ProvenanceRecordV3,VoiceCastingV3}.schema.json`;
  `contracts/examples/v3_cast/valid/*.json` (7); `contracts/examples/v3_cast/invalid/*.json` (17:
  3 × `CastForecastV3`, 2 × `CastWardrobePlanV3`, 3 × `VoiceCastingV3`, 3 × `CastLockV3`, 3 × `CastLockBodyV3`,
  1 × `CastLockViewV3`, 2 × `ProvenanceRecordV3`); `contracts/examples/v3_cast/manifest.json`.
- **`make contracts-check`, its own line** (the base's was `146 / 118 / 190`):
  `contracts 2.19.0: 153 schemas, 125 valid and 207 invalid examples; OK` — 153 / 125 as the note §5.7 expects,
  207 ≥ 197. `len(CORE_PAYLOADS)` 94 → 101.
- **The clean-checkout regeneration (C-T1 h)** — `test_c1_clean_checkout_regeneration_is_byte_identical` on the
  committed tree: `git -C <repo-root> archive HEAD microdrama` [c12], `make contracts` in the export
  (`PY=<venv python>`), `diff -r` of the complete `contracts/` tree — empty; it passed in the detached scratch
  worktree at this commit's tree and in the whole `tests/contract` run there. The report-level command and its
  empty diff are recorded once more after the last commit (P14).
- **Red** (a pristine export of `691ec42`, the final test files copied in — `run_export.sh p8-red`,
  `rc=2 :: 2 errors in 1.19s`; the test files alone on `wip/c1-p8-red` `fd4d1a8`), in `X/contract/contracts/`:
  - `test_generated_contracts.py` and `test_v3_cast_contracts.py` — **the base has no entry point**: `ImportError:
    cannot import name 'V3_CAST_VALID_BUILDERS' from 'microdrama.contracts.examples'` (a collection error, not a
    behavioural line — said so here as the brief asks);
  - the `94 → 101` pin, through a scratch test on the same export (`test_zz_c1_p8_red_count.py`, never
    committed): `test_the_v3_cast_family_is_registered` — **`AssertionError: assert 94 == 101`** (behavioural).
  - **The four `git diff` pins and the regeneration pin have no behavioural red on the base** (green there by
    construction — fact 25): each has a mutation check instead (the table below).
- **Green — `X/contract/contracts/test_v3_cast_contracts.py`** (new; 55 cases with the parametrized ones) and
  the C1 block of `test_generated_contracts.py` (6 tests; B1's five and the four A tests unedited):
  - [c13] `test_the_mapping_matches_the_spec_table_row_by_row` — all twelve phase-C §2.1 rows against
    `EXPECTED_PICK_MAPPING`, written out in the test (class, reference kind, asset kind, ordered parts, ONE exact
    rendered key per row) and never read from the mapping;
  - `test_the_mapping_s_properties` — no key of one kind equals another's; the twelve prefixes distinct;
    `ref_kind = asset_kind` over the data; the eight-kind image and the nine-member vocabulary; `STYLE` admitted
    and produced by no rule; `IdentityAssetKind` five; `CAST_PICK_KINDS` twelve and without `THUMBNAIL`;
    `CAST_PICK_SELECTION_MODE` equal to the class table; the two candidate kinds (no `ASSET`); every DDL-backed
    vocabulary;
  - `test_cast_ref_key_names_the_spec_s_parts_in_order`; `test_cast_ref_key_refuses_a_wrong_arity` (parametrized
    over the twelve kinds); `::test_cast_ref_key_refuses_an_empty_part` (L29/L34: blank and whitespace-only,
    never trimmed into validity); `::test_cast_ref_key_refuses_a_part_containing_a_colon` [c13] (the ambiguous
    split `('a:b', 'c')` versus `('a', 'b:c')`, and no two part tuples of one kind rendering one key);
  - `test_the_seven_models_are_registered_in_their_own_family`; `test_v3_cast_record_id_derives_from_slug_scope_and_key`;
    `test_the_row_records_are_module_local_not_generated`;
  - [c11] `test_every_v3_cast_example_is_sealed_and_self_consistent` (the four documents: seal and **scoped**
    record id recomputed; the committed example file is this record) and
    `test_every_unsealed_v3_cast_example_validates_under_its_own_contract` (the lock body, the lock view, the
    provenance record);
  - [c10] `test_a_blocked_forecast_has_no_proposal_and_a_ready_one_carries_both`;
  - [c11] `test_a_shortlist_only_voice_casting_validates_and_each_shortlist_hash_is_its_own`,
    `test_a_sheet_or_an_upload_never_stands_before_an_audition`,
    `test_an_audition_is_an_other_one_with_a_reason_or_a_catalogue_one_with_an_entry`;
  - `test_the_wardrobe_plan_refuses_an_empty_interval_and_a_duplicate_pick`;
    `test_the_lock_document_validates_structure_only` (nine cases — the rule over picks AND derived members;
    a voice tuple's reference named by a pick is NOT refused here); L19/L25
    `test_a_lock_body_with_a_duplicate_member_is_refused`; `test_the_lock_view_carries_the_relaxed_fields_as_none`;
    `test_the_provenance_record_names_its_vocabularies`;
  - `test_every_invalid_example_is_refused_by_its_own_rule` (17 cases) and
    `test_every_registered_model_has_an_invalid_case_and_the_seals_of_the_invalid_documents_are_sound`;
  - `test_v1_v2_validation_unchanged` — `IdentityLock` without either field refused; `RefKind("PROP")` and
    `IdentityAssetKind("PROP")` raise; five and three members; `pick` and `PROVIDER_LOCK_BUSY` absent (OR-2).
  - **In `test_generated_contracts.py`:** `C1_BASE = f61ed42717f60e43541de1c9e6011d4468bb4c56` and
    `C1_SOURCE_BASE = 7d007c0a7ca78dfcbae6ac6f711f674bc502aae0` beside `B1_BASE`; the set equality subtracts
    `V3_CAST_VALID_BUILDERS`; `len(CORE_PAYLOADS) == 101`;
    `test_c1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_c1_diff`,
    `test_c1_v1_v2_and_ab_v3_contract_modules_are_byte_identical_across_the_c1_diff` (against `C1_SOURCE_BASE`
    whole; against `C1_BASE` the one authorized P0.5 path),
    `test_c1_the_v3_and_v3_story_families_are_untouched` (likewise: `SeasonDemandListV3.schema.json` is P0.5's),
    `test_c1_no_v3_cast_model_or_example_under_v1_or_v2`, `test_c1_clean_checkout_regeneration_is_byte_identical`,
    `test_c1_v3_cast_examples_validate_under_their_own_manifest`. A Git object or path error fails each pin
    (they assert git's status), never reading as an empty diff.
- **Green and re-run on the COMMITTED tree** (a detached scratch worktree at the commit's tree —
  `chain2.sh p8wt`, stop-on-failure; the worktree run of the two files was `73 passed, 1 failed`, the one being
  the regeneration test, which reads `HEAD` and so stands only once the artifacts are committed):
  - the two files → `19 passed in 67.10s` (`test_generated_contracts.py`, every test);
  - **the whole `tests/contract`** → `567 passed in 356.81s (0:05:56)` (`p8wt-contract`);
  - `X/unit/contracts` → `40 passed in 1.29s`; `X/unit/pipeline/test_pipeline_world.py` → `5 passed in 8.54s`
    (unedited — C1 registers no job type);
  - `make lint` → `All checks passed!` / `827 files already formatted`; `make contracts-check` → the line above.
- **Mutation checks [c12]** — a detached scratch worktree at the commit's tree (`git worktree add --detach`,
  removed with `git worktree remove`); each pin passes first, then fails naming the mutated path after ONE byte
  appended to one pinned file and committed (`/tmp/claude-0/c1-logs/p8-mut.out`):

  | pin | one byte appended to | result |
  |---|---|---|
  | `test_c1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_c1_diff` | `contracts/schemas/v1/SeasonScope.schema.json` | `1 passed` → `1 failed`, naming the path |
  | `test_c1_v1_v2_and_ab_v3_contract_modules_are_byte_identical_across_the_c1_diff` | `src/microdrama/contracts/enums.py` | `1 passed` → `1 failed`, naming the path |
  | `test_c1_the_v3_and_v3_story_families_are_untouched` | `contracts/schemas/v3/V3DecisionCommand.schema.json` | `1 passed` → `1 failed`, naming the path |
  | `test_c1_clean_checkout_regeneration_is_byte_identical` | `contracts/examples/v3_cast/manifest.json` | `1 passed` → `1 failed`, naming the path |

- **First-run corrections to the drafts** (found by a dry run in pristine exports — `/tmp/claude-0/c1-scripts/p08_dry.sh`
  — before anything entered the tree): the wardrobe example's `entity_id="fon:apron"` was refused by
  `Identifier` (→ `"fon"`); the apply script's import list lacked `CastForecastV3`; in the tests, the upload-state
  order, `_INVALID_CASES <= names`, a `VoiceCastingSheetV3` without its required `template_fallback`, the
  interval rule exercised with a zero bound (which the field constraint already refuses — now two positive
  bounds), the lock-document cases rewritten (three muddled ones → nine), and the seals' soundness proved
  through the model rather than a hash over the JSON payload (the JSON datetime form is not the canonical one).

## P9 — `CastV3Store`

Commit: `b7a10e2` (its tree `e07b485` is byte-identical to the tree the mutation checks ran on — `wip/c1-p9`
`54a7364`, a scratch branch never merged).

- **New source — `S/cast_v3/` (the package's `__init__.py`) and `S/cast_v3/store.py`** (note §6, as the build
  log's P9 entry pins it): `CAST_V3_RECORD_MODELS` (the four slugs → models); `slug_of`; `CastScope` and
  `resolve_cast_scope(tx, planning_scope_id, *, season_id=None)` (rule 3 — the scope resolved **by kind**: an
  initial scope by its season id through its `season_tracks` row, an extension by its id and owning season;
  `NotFound` / `WorkflowMismatch` by name / `Conflict` for a scope of another season when the caller names its
  own season [c6]); `CastV3Store.save_bundle(tx, records, *, season_id=None)` under the seven rules — no lock,
  one scope per bundle, the scope exists and is V3's, the identity recomputed (`v3_cast_record_id(slug, scope,
  *cast_identity_key())`), B1's record rules with the predecessor read and the `current` flip constrained by
  the bundle's scope, the order `(slug, record_id, version)`, and **the savepoint** (`SAVEPOINT` /
  `ROLLBACK TO SAVEPOINT` / `RELEASE SAVEPOINT` through `tx.execute` — `S/persistence/db.py` is not edited);
  `CastV3Store.read(tx, record_type, record_id, *, planning_scope_id, version=None, season_id=None)` — the
  scope check first, the selection carrying the scope, then model validation (a schema-invalid payload →
  `Conflict` "schema-invalid" with its location), the identity recomputed from the payload's own scope, the
  seal (a stale seal → `Conflict` by the seal's name), the column hash, and the **four-way comparison [c6]**
  (row scope = payload scope = the scope asked for; record id; version) → `Conflict` "the stored V3 cast
  document row disagrees with its payload". The store commits nothing and catches nothing of the caller's.
- **Tests — `X/integration/v3/test_cast_v3_store.py`** (new, 25 cases) and the support module
  `X/integration/v3/c1_support.py` (the `bN_support.py` precedent; an extension scope by direct SQL — fact 8,
  said in its docstring):
  - B1's three, mirrored: `test_save_bundle_appends_consecutively_and_flips_current`,
    `test_save_bundle_refuses_gap_versions_and_duplicates`, `test_read_revalidates_the_model_and_reverifies_the_hash`;
  - L50 `test_a_schema_invalid_stored_payload_is_a_typed_conflict_for_every_slug` (the four slugs);
  - **C-T1 (g):** `test_the_same_key_in_two_scopes_has_two_record_ids`,
    `test_an_extension_write_leaves_the_initial_scopes_current_row_byte_identical` (fact 8),
    `test_a_read_in_the_wrong_scope_answers_none_both_ways`, `test_an_id_minted_for_one_scope_cannot_be_stored_under_another`
    (rule 4), `test_a_stored_payload_of_another_scope_is_a_conflict` (a row by direct SQL),
    `test_a_sealed_payload_stored_under_the_wrong_row_version_is_a_conflict` [c6],
    `test_a_v1_seasons_scope_is_refused_by_name_before_any_write`, `test_an_extension_scope_of_another_season_is_refused`
    [c6];
  - **the savepoint [c6]:** `test_a_bundle_rolls_back_whole` (L15),
    `test_a_refused_third_record_leaves_no_bundle_row_when_the_caller_catches_and_commits` (the third record's
    Python refusal, caught by the caller, which then commits its unrelated work: no bundle row, the standing
    document still current), `test_a_database_error_inside_the_bundle_rolls_back_to_the_savepoint` (a **server-side**
    refusal — a trigger the test installs on the third record's id; the server's error propagates, the transaction
    is usable again, no partial bundle);
  - `test_save_bundle_writes_in_a_deterministic_order` (by physical `ctid`), `test_save_bundle_refuses_a_replayed_bundle_and_writes_nothing`
    (L3/L47), `test_a_mixed_scope_bundle_is_refused`, `test_an_unknown_scope_is_not_found` (L53),
    `test_an_unregistered_model_is_a_conflict` (B1's intake — fail-closed), `test_save_bundle_refuses_a_stale_seal_before_any_write`,
    `test_the_store_takes_no_lock_under_the_tracer` (enforce mode; the only event is the caller's `season_tracks` lock).
- **Red** (a pristine export of `eb144dd`, the final test files copied in — `run_export.sh p9-red`,
  `rc=2 :: 1 error in 0.64s`; the test files alone on `wip/c1-p9-red` `a4252b2`): `X/integration/v3/test_cast_v3_store.py`
  — **the base has no entry point**: `ModuleNotFoundError: No module named 'microdrama.cast_v3'` (a collection
  error, not a behavioural line — said so here as the brief asks).
- **Green and re-run** (`chain2.sh p9`, stop-on-failure): `test_cast_v3_store.py` → `25 passed in 16.43s`;
  B1's two guard cases `X/integration/v3/test_lock_order.py::test_b1_tables_are_l27_guarded_not_leaf` and
  `::test_a_story_document_locked_before_its_scope_track_is_an_lo3_breach` (unedited) → `2 passed in 8.23s`;
  B1's `X/integration/v3/test_story_v3_store.py` (unedited) → `4 passed in 6.79s`. `make lint` → `All checks
  passed!` / `831 files already formatted`.
- **Mutation checks (L27)** — a detached scratch worktree at the commit's tree; each guard reverted **alone**
  and committed, each named test red (`/tmp/claude-0/c1-logs/p9-mut.out`, spec `p9-mutations.txt`):

  | guard reverted | the tests that went red |
  |---|---|
  | rule 7 — the savepoint rollback [c6] | the caught-refusal case and the server-error case (2) |
  | rule 4 — the identity recomputed | `test_an_id_minted_for_one_scope_cannot_be_stored_under_another` |
  | rule 3 — the workflow guard | `test_a_v1_seasons_scope_is_refused_by_name_before_any_write` |
  | rule 6 — the deterministic order | `test_save_bundle_writes_in_a_deterministic_order` |
  | [c6] the row/payload version comparison | `test_a_sealed_payload_stored_under_the_wrong_row_version_is_a_conflict` |
  | [c6] the row/payload scope comparison | `test_a_stored_payload_of_another_scope_is_a_conflict` |
  | the scope in the read's own selection | `test_a_read_in_the_wrong_scope_answers_none_both_ways` |
  | rule 5 — the strict duplicate refusal | the gap-and-duplicates case and the replay case (2) |
  | rule 5 — consecutive versions | the gap-and-duplicates case and `test_a_bundle_rolls_back_whole` (2) |
  | rule 5 — the seal before a write | `test_save_bundle_refuses_a_stale_seal_before_any_write` |
  | rule 2 — one scope per bundle | `test_a_mixed_scope_bundle_is_refused` |
  | L50 — the typed `Conflict` for a schema-invalid payload | the four parametrized cases (4) |

  **Not separately killed:** the predecessor read's and the `current` flip's own `planning_scope_id`
  constraint (rule 5's second half). A record id is minted for ONE scope (rule 4 — killed above) and 0085's
  one-current index is per `(contract_type, record_id)`, so no typed path reaches a cross-scope predecessor; the
  constraint is defence in depth behind rule 4. (A first draft of the extension test tried to prove it with a
  broken writer's colliding row — the same record id current in two scopes — and the DDL refused that row's
  successor with `DuplicateSemanticKey` on the one-current index: the premise is outside the table's invariants,
  so the test keeps its simple form.)
- **First-run corrections to the drafts** (a dry run in pristine exports, before anything entered the tree):
  `WorkflowMismatch` is `microdrama.core.workflow`'s, not `contracts.errors'`; the `read` compared
  `UUID(row["planning_scope_id"])` — psycopg already answers a `UUID` object (`AttributeError`); the test
  helper derived a record id without the record's own identity key for the two keyed slugs (now
  `cast_identity_key()`); the stale seal was reported as "schema-invalid" (now by the seal's name); the
  database-error case did not drive the store at all (now the trigger); `CREATE TRIGGER … WHEN (NEW.record_id = %s)`
  takes no bind parameter (the id is a literal in the function); twelve nested `with` pairs merged (ruff SIM117).

## P10 — the workflow-aware kinds and the typed reference builder/reader

Commit: `5cc61f8` (its tree `ed1bebc` is byte-identical to the tree the mutation checks ran on — `wip/c1-p10`
`76bb6bc`, a scratch branch never merged).

- **New source — `S/cast_v3/kinds.py` and `S/cast_v3/references.py`** (note §7.1–§7.2, as the build log's P10
  entry pins them): `ref_kind_vocabulary(tx, *, season_id)` — `RefKind` (five) for a `v1` season,
  `CastRefKindV3` (nine) for a `v3` season, through `season_workflow_version` (a plain read; a missing season
  `NotFound`); `resolve_ref_kind(tx, *, season_id, value)` — the same choice on one value (the enum's own
  `ValueError` outside the season's vocabulary). `CastReferenceV3` — one field per `reference_versions` column
  (0002, 0004's `asset_id`, 0090's two), `ref_kind: CastRefKindV3`; `insert_cast_reference(tx, *, season_id,
  pick_kind, key_parts, asset_id, content_sha256, cache_key, character_key=None, state="PROVISIONAL",
  parent_reference_version_id=None, invalidation_generation=None)` — refuses unless the season is `v3`
  (`require_workflow(expected="v3")`, before any write), derives `ref_kind` from the §2.1 rule and the key from
  `cast_ref_key`, refuses an unknown `state` by name, takes the next version itself
  (`COALESCE(MAX(version), 0) + 1`), `id = cast_reference_id(season_id, ref_kind, ref_key, version)` (the
  contract module's one definition), one `insert_row`, no lock, and returns the row as `read_cast_reference`
  reads it; `read_cast_reference(tx, reference_version_id)` — a `v1` season's row is `WorkflowMismatch`, a
  missing row `NotFound`. `CALLER_SEQUENCE` / `FK_PARENTS` document the caller's sequence of note §9.2 [c9] as
  data (P13's lock-order test compares `FK_PARENTS` with `pg_constraint`).
- **Tests — `X/integration/v3/test_cast_v3_references.py`** (new; 22 cases — eleven tests, one parametrized
  over the twelve kinds), every builder case driven with the **exact keys of P8's independent table**
  (`EXPECTED_PICK_MAPPING`, imported from `tests/contract/contracts/test_v3_cast_contracts.py` — one table,
  two lanes [c13]):
  - C-T1 (e) `test_each_of_the_twelve_pick_kinds_roundtrips_through_the_typed_builder_and_reader` — the kind is
    the row's, the key is exactly the expected one, `id == cast_reference_id(…, 1)`, the typed reader answers an
    equal record with `ref_kind` a `CastRefKindV3`; a second version of the same reference is version 2 and the
    first still resolves by its id;
  - `test_the_four_new_kinds_are_admitted_on_a_v3_season` (and none is an `IdentityAssetKind` — the V1 enum is
    not grown); C-T1 (c) `test_the_v1_vocabulary_refuses_each_new_kind`; L20
    `test_the_kind_vocabulary_follows_the_seasons_workflow_version` (`STYLE` resolves on a `v3` season and is
    written by nothing);
  - L6 `test_a_v1_season_is_refused_before_any_write` (`WorkflowMismatch`, nothing written; a season that does
    not stand `NotFound`); `test_a_v1_seasons_reference_row_is_refused_by_name_on_read`;
  - L3 `test_a_replayed_insert_is_a_duplicate_not_a_second_row` (the same `cache_key` → `DuplicateSemanticKey`
    on `reference_versions_season_id_cache_key_key`; and, by direct SQL, the same
    `(season_id, ref_kind, ref_key, version)` under another cache key → `DuplicateSemanticKey` on
    `reference_versions_season_id_ref_kind_ref_key_version_key` — the one a lost allocation race lands on);
    `test_the_cache_key_guard_is_never_weakened` (another key of the kind, another kind — refused; the
    constraint read back from `pg_constraint`);
  - `test_the_namespace_and_the_kind_cannot_disagree` (`STYLE` unreachable; a rule whose prefix is another
    kind's refused by name before any write; a key part carrying a colon refused by name [c13]);
    `test_face_sheet_view_and_expression_of_one_character_stay_in_separate_candidate_sets` [c13] (three
    distinct `(ref_kind, ref_key)` pairs under one `ref_kind FACE`, through the builder, with the expected
    keys; three version streams);
  - `test_the_candidate_binding_is_written_once` (both columns set at INSERT; each refuses an UPDATE —
    `23514`, `… is immutable`; the row reads the same after).
- **Red** (a pristine export of `b7a10e2`, the final test file copied in — `run_export.sh p10-red`,
  `rc=2 :: 1 error in 2.36s`; the test file alone on `wip/c1-p10-red` `0522b4b`): **the base has no entry
  point** — `ModuleNotFoundError: No module named 'microdrama.cast_v3.kinds'` (a collection error, not a
  behavioural line — said so here as the brief asks).
- **Green and re-run** (`chain2.sh p10`, stop-on-failure): `test_cast_v3_references.py` → `22 passed in
  16.10s`; **the whole `X/unit/references/` lane, unedited** → `70 passed in 136.60s (0:02:16)`. `make lint`
  → `All checks passed!` / `834 files already formatted`.
- **Mutation checks (L27)** — a detached scratch worktree at the commit's tree; each guard reverted **alone**
  (`/tmp/claude-0/c1-logs/p10-mut.out`, spec `p10-mutations.txt`):

  | guard reverted | the tests that went red |
  |---|---|
  | the builder's `expected="v3"` guard (before any write) | `test_a_v1_season_is_refused_before_any_write` |
  | the reader's `expected="v3"` guard | `test_a_v1_seasons_reference_row_is_refused_by_name_on_read` |
  | the kind vocabulary's `v1` arm (the nine kinds for a V1 season) | `test_the_kind_vocabulary_follows_the_seasons_workflow_version`, `test_the_v1_vocabulary_refuses_each_new_kind` |
  | `cast_ref_key`'s colon refusal [c13] | P8's `test_cast_ref_key_refuses_a_part_containing_a_colon`, `test_the_namespace_and_the_kind_cannot_disagree` |
  | `cast_ref_key`'s namespace guard | `test_the_namespace_and_the_kind_cannot_disagree` |
  | the recomputed reference identity (a random id) | the twelve-kind roundtrip (12 cases) |
  | the next-version allocation (always version 1) | the twelve-kind roundtrip (12 cases) |

- **First-run corrections to the drafts** (a dry run in a pristine export): `WorkflowMismatch`'s module (as in
  P9); the drafts' second definition of `cast_reference_id` beside the builder (now the contract module's
  one); the test helper passed `cache_key` twice; the replay case now also proves the version unique.

## P11 — the lock builder, the lock readers, the version-tagged reader — and the three V1 lookups

Commit: `f888a80` (its tree `b650baf` is byte-identical to the tree the mutation checks ran on — `wip/c1-p11`
`c0475a2`, a scratch branch never merged).

- **New source — `S/cast_v3/locks.py`** (note §7.3, as the build log's P11 entry pins it): `build_cast_lock_body(...)`
  (pure; `lock_id = cast_lock_id(planning_scope_id, version)`), `next_lock_version(tx, season_id)`,
  `insert_cast_lock(tx, *, body)` — refuses unless the season is `v3`; the scope must belong to that season;
  **memberships from `body.members` only [c7]**, each member checked against its reference row as it stands
  (`ref_kind`, `ref_key`, `version`, `asset_id`, `content_sha256`; another season, another workflow) and against
  its entry in the exact scoped `CastLockV3` document (read through `CastV3Store.read`), the body's members being
  exactly the reference versions the document names; the document's three agreements (seal = the ref's
  `content_sha256`, `approval_event_id`, `cast_lock_hash`); the row's **version allocated season-wide** (a body not
  built for the allocated version and its derived id is `Conflict`); an approval event spent by exactly one lock
  row (a replay is a named `DuplicateSemanticKey` before the INSERT); the row with `source_episode_id` and
  `release_package_hash` NULL; the memberships in `reference_version_id` order with `asset_kind = ref_kind`; no
  lock taken (`CALLER_SEQUENCE` / `FK_PARENTS` for P13's lock-order test); it is not `IdentityLocks.create_lock`
  and calls nothing of it. `read_cast_lock(tx, lock_id)`; `current_cast_lock(tx, *, season_id, planning_scope_id)`
  — both arguments required; the scope's locks only (through `body->>'planning_scope_id'`), newest first, A4's
  rule applied to the newest; on every read the stored body is validated and compared with its columns, the two
  V1-only columns must be NULL, the document is re-read and each **persisted membership** compared with its body
  entry [c7]. `read_identity_lock(tx, *, season_id, planning_scope_id=None)` — `v1`: `IdentityLocks.current_lock_row`
  and `.members` (imported) and the `LockView` built as `ReferencesService.current_lock` builds it; `v3`:
  `current_cast_lock`. `IdentityLockView = LockView | CastLockViewV3` is defined here (the contracts package never
  imports `S/references/`).
- **The three V1 lookups [c4]** (fact 28) — **the only change to V1 code**; `git diff --unified=0 C1_BASE` shows five
  hunks, each starting on its base side inside fact 28's ranges:
  - `S/references/service.py` — the render gate: `require_workflow(tx, season_id=lock["season_id"], expected="v1")`
    after its missing-lock `Conflict` (hunk `@@ -353,0`); the claim: the SELECT reads `season_id` beside `version`
    and the guard runs before the version is used (hunks `@@ -463`, `@@ -466,0`);
  - `S/qa/comparison.py` — `_intent`: the SELECT reads `season_id`, and the guard sits BETWEEN the existence read
    and the missing-lock `NotFound` (hunks `@@ -612`, `@@ -613,0`; a function-local import keeps this module's only
    edit inside those lines). The missing-lock branch itself is byte-identical.
- **Tests** — new `X/integration/v3/test_cast_v3_locks.py` (36 cases), the lock-building helpers moved into
  `X/integration/v3/c1_support.py` (`cast_lock`, `prepared_lock`, `under_caller_sequence`, … — the caller's
  documented sequence: the scope track, the season row, the approval row, then `FOR UPDATE` on the members in id
  order), and the two lookup files:
  - C-T1 (e) `test_a_v3_lock_with_null_source_and_package_roundtrips_through_the_typed_builder_and_reader` (a real
    document through the store; the row's two columns NULL **in the table**; an equal `CastLockViewV3`),
    `test_every_pick_kind_roundtrips_through_the_lock_view` (parametrized over the twelve pick kinds through
    `insert_cast_reference`; `asset_kind = ref_kind`), `test_memberships_come_from_the_body_only` [c7];
  - [c7] `test_two_scopes_of_one_season_resolve_independently`, `test_the_row_version_is_allocated_season_wide`,
    `test_a_scope_of_another_season_is_refused`;
  - L14/L36 `test_a_member_that_disagrees_with_its_reference_row_is_refused` (five fields; by name),
    `test_a_member_of_another_season_and_of_another_workflow_is_refused`;
    `test_a_membership_that_disagrees_with_its_body_entry_is_refused` (a changed hash, kind or key; a member the
    document does not list; a listed one dropped);
  - L37/L40 `test_a_document_whose_approval_event_or_hash_disagrees_with_the_body_is_refused` (seal,
    `approval_event_id`, `cast_lock_hash`); L53 `test_a_missing_or_mismatched_cast_lock_document_is_refused`;
  - L41 `test_a_persisted_membership_that_disagrees_with_the_body_is_a_conflict_on_read` (a row by direct SQL:
    an extra member, a missing one, a differing asset, hash or kind); L39
    `test_a_lock_body_that_disagrees_with_its_columns_is_a_conflict_on_read`;
  - L6 `test_a_v1_season_is_refused_before_any_write` (a `v1` season with **no** `season_tracks` row — the scope
    resolver alone would answer `NotFound`; the builder's own guard answers `WorkflowMismatch` first), L3/L37
    `test_a_replayed_lock_insert_is_a_duplicate` (`DuplicateSemanticKey`, nothing written);
  - C-T1 (b) `test_a_v1_lock_still_carries_both_fields_through_the_v1_path` (the real episode-one approval through
    the references lane's `World`); C-T1 (f) `test_the_v1_arm_of_the_workflow_aware_reader_equals_the_v1_reader`
    (a `LockView` equal to `ReferencesService.current_lock`'s, twelve members); L20/L44
    `test_the_version_tagged_reader_dispatches_on_workflow_version`; L35
    `test_a_lock_whose_approval_was_superseded_is_not_the_current_lock` (a REAL supersession through B5's own
    `_seed_v3_scope` / `_supersede`: the older lock's approval superseded — the newest still answers; the newest's
    superseded — `None`, never an older lock, while both still read by id);
  - **the lookups [c4]** — `X/unit/references/test_v1_lock_lookups_references.py`:
    `test_the_render_gate_refuses_a_v3_lock_by_name`, `test_the_reference_claim_refuses_a_v3_lock_by_name` (a V1
    later episode whose `identity_lock_id` names a real V3 lock, the pointer set by direct SQL: `WorkflowMismatch`
    with `{"expected": "v1", "actual": "v3"}`; no job, reservation or budget account; the episode unmoved),
    `test_a_v1_lock_still_renders_and_claims` (the V1 arm, and the two typed missing-lock `Conflict` s unchanged);
    `X/unit/qa/test_v1_lock_lookups_comparison.py`: `test_the_comparison_refuses_a_v3_lock_by_name` (a comparator
    spy is never reached; no finding persisted), beside the unedited `test_comparison_canon_anchors.py` (the V1
    success and the typed `NotFound`).
- **Red** — two lines, on the final test files:
  - (a) a pristine export of `5cc61f8` (`run_export.sh p11-red`, `rc=2 :: 3 errors`): **the base has no entry
    point** — `ModuleNotFoundError: No module named 'microdrama.cast_v3.locks'` (a collection error, not a
    behavioural line — said so here as the brief asks);
  - (b) **the behavioural red of the three V1 edits**: the same export with P11's lock module and **without** the
    three edits (`run_export.sh p11-red-v1`, `rc=1 :: 3 failed, 1 passed`): the comparison — `AssertionError: the
    comparator was reached with a V3 lock` (wrapped in `ProviderError: comparison failed after dispatch; the charge
    is kept`); the render gate — the V3 lock read as V1 authority and refused for another reason (`Conflict: the
    identity lock names superseded versions …`); the claim — `Failed: DID NOT RAISE WorkflowMismatch`. The
    tests alone are on `wip/c1-p11-red` `05565d5`.
- **Green and re-run** (`chain2.sh p11`, stop-on-failure; the lock tests on the final files):
  `test_cast_v3_locks.py` → `36 passed in 30.79s`; **the whole `X/unit/qa/` lane** → `187 passed in 426.39s
  (0:07:06)`; **the whole `X/unit/references/` lane** → `73 passed in 139.62s (0:02:19)` (both lanes unedited
  except the one new lookup file each — `test_references_lock_hook.py`, `test_references_render_gate.py`,
  `test_references_prepare.py` and `test_comparison_canon_anchors.py` run inside them, unedited); B5's
  `X/integration/v3/test_v3_story_lock_decisions.py` → `32 passed in 442.30s (0:07:22)`; the two integration files
  that carry a lock id, `X/integration/pipeline/test_full_mock_path.py` and
  `X/integration/validation/test_at03_identity_lock.py` → `4 passed in 448.17s (0:07:28)`. `make lint` → `All
  checks passed!` / `838 files already formatted`.
- **Mutation checks (L27)** — a detached scratch worktree at the commit's tree; each guard reverted **alone**
  (`/tmp/claude-0/c1-logs/p11-mut.out`, spec `p11-mutations.txt`) — **all twenty caught**:

  | guard reverted | the tests that went red |
  |---|---|
  | `insert_cast_lock`'s `v3` guard | `test_a_v1_season_is_refused_before_any_write` |
  | the document's three agreements | `test_a_document_whose_approval_event_or_hash_disagrees_with_the_body_is_refused` (3) |
  | the member set = the document's reference versions | `test_a_membership_that_disagrees_with_its_body_entry_is_refused` |
  | a member against its document entry | the same case |
  | **the lock builder's member comparison against the reference row** | `test_a_member_that_disagrees_with_its_reference_row_is_refused` (5) |
  | a member of another season / of another workflow | `test_a_member_of_another_season_and_of_another_workflow_is_refused` (each alone) |
  | the season-wide version and the derived id | `test_the_row_version_is_allocated_season_wide` |
  | the spent approval | `test_a_replayed_lock_insert_is_a_duplicate` |
  | `asset_kind = ref_kind` | the twelve-kind roundtrip (12) |
  | the body against its columns on read | `test_a_lock_body_that_disagrees_with_its_columns_is_a_conflict_on_read` |
  | the persisted member set / its body entry | `test_a_persisted_membership_that_disagrees_with_the_body_is_a_conflict_on_read` (each alone) |
  | `current_cast_lock`'s scope selection / its `v3` guard | `test_two_scopes_of_one_season_resolve_independently` / `test_a_v1_season_is_refused_before_any_write` |
  | A4's rule | `test_a_lock_whose_approval_was_superseded_is_not_the_current_lock` |
  | the version-tagged reader's `v3` arm | `test_the_version_tagged_reader_dispatches_on_workflow_version` |
  | **V1 lookup 1 — the render gate's check** | `test_the_render_gate_refuses_a_v3_lock_by_name` |
  | **V1 lookup 2 — the claim's check** | `test_the_reference_claim_refuses_a_v3_lock_by_name` |
  | **V1 lookup 3 — the comparison's check** | `test_the_comparison_refuses_a_v3_lock_by_name` |

- **What the build caught on its own surfaces:**
  - the first form of the comparison edit (the guard placed after the missing-lock `raise`) put a hunk at base
    `:617` — one line past fact 28's `:610-616`; it was re-anchored between the existence read and the `NotFound`;
  - **that re-anchoring dropped the missing-lock branch**, and the unedited
    `test_comparison_canon_anchors.py::test_unknown_identity_lock_id_is_a_typed_not_found` went red in the whole
    `tests/unit/qa` run (`DID NOT RAISE NotFound`) — restored before anything was committed (the brief's named files
    alone would have run it too; the whole lane was run because the edit touches shared V1 code);
  - the tracer's LO-3 guard refused a test caller that locked ANOTHER season's `season_extensions` row — the right
    answer: a caller holds only its own scope lock, so the builder's own "another season" refusal is what a foreign
    scope meets;
  - the first draft of the `v1` refusal case could not tell the builder's guard from the scope resolver's (the
    same `WorkflowMismatch` shape) — it now uses a `v1` season with no `season_tracks` row.

## P12 — the row records and their DDL agreement

Commit: `341f333` (its tree `a63ce83` is byte-identical to the tree the mutation checks ran on — `wip/c1-p12`
`8e1bcef`, a scratch branch never merged).

- **New source — `S/cast_v3/records.py`** (note §5.6, §10, §11, as the build log's P12 entry pins it): one thin
  insert/read pair per new table over the module-local row records — `insert_pick_item` / `read_pick_item`,
  `insert_pick_vote` / `read_pick_vote`, `insert_catalogue_entry` / `read_catalogue_entry`,
  `insert_provenance_record` / `read_provenance_record`, `insert_voice_upload` / `read_voice_upload` — over
  `ROW_TABLES` (five: the four row records of §5.6 and `ProvenanceRecordV3`). No business rule, no lock, no
  upsert: the DDL is the authority, and a refusal is the server's own, translated.
- **Tests — `X/integration/v3/test_cast_v3_records.py`** (new, 11 cases):
  - `test_each_row_record_roundtrips_once` (parametrized over the five tables: every field equal — the enums,
    the jsonb cells, the timestamps; a missing id `None`; a replayed insert the server's `DuplicateSemanticKey`,
    `23505`); `test_the_row_records_field_names_are_the_ddl_columns` (each record's field set = its table's
    columns);
  - **C-T1 (a), the DDL ↔ contract half:** `test_every_ddl_check_vocabulary_equals_its_constant` — every CHECK
    vocabulary of the six new tables read back from `pg_get_constraintdef` equals its Python constant: the
    twelve pick kinds, the two candidate kinds, the two selection modes and their tie to the kinds, the eight
    target kinds, the three catalogue sources, the three voice kinds, the five upload states and the one slot,
    the seven subject kinds, the nine bases (OR-5 A), the four document slugs, the **`candidate_id` forms CHECK
    [c3]** (canonical UUID text for `REFERENCE_VERSION`; UUID text or exactly `'other:' || id` for
    `CATALOG_ENTRY`); the six lanes on `jobs` and `reservations` (CD1) and the nine kinds on
    `reference_versions.ref_kind` and `identity_lock_assets.asset_kind` (C-7); and the **name set** of every
    CHECK on the six new tables is pinned;
  - [c3] `test_the_vote_candidate_id_forms_roundtrip` (all three forms roundtrip; a tag naming another vote, the
    tag under `REFERENCE_VERSION`, an upper-case and an unhyphenated UUID text, and `ASSET` are refused by the
    model — the same rule the CHECK enforces); `test_the_pick_item_model_refuses_what_the_ddl_refuses` (the class
    tie, the target pair, `THUMBNAIL`, a `STYLE` target; every kind's own class and exact key through the
    record);
  - [c10] `test_a_library_item_whose_demand_is_in_no_demand_list_roundtrips` (a `MUSIC_LIB` and an `SFX_LIB` item
    with a synthetic `demand_id` in the cast namespace — C2 pins the derivation — and their
    `(target_ref_kind, target_ref_key)` per the mapping: `music:<season>:tense-drone`,
    `sfx:<season>:rain-loop`); `test_a_blocked_forecast_roundtrips_with_no_proposal` (through the store, under
    the scope lock; the stored payload carries neither key's value).
- **Red** (a pristine export of `f888a80`, the final test file copied in — `run_export.sh p12-red`,
  `rc=2 :: 1 error`; the test file alone on `wip/c1-p12-red` `0fcc8ed`): **the base has no entry point** —
  `ModuleNotFoundError: No module named 'microdrama.cast_v3.records'` (a collection error, not a behavioural
  line — said so here as the brief asks).
- **Green and re-run** (`chain2.sh p12`, stop-on-failure): `test_cast_v3_records.py` → `11 passed in 11.08s`;
  **the whole `tests/contract`** → `567 passed in 337.23s (0:05:37)` (fact 12); **the whole
  `tests/integration/persistence`** → `189 passed in 214.59s (0:03:34)`. `make lint` → `All checks passed!` /
  `840 files already formatted`.
- **Mutation checks (L27)** — a detached scratch worktree at the commit's tree; each guard reverted **alone**
  (`/tmp/claude-0/c1-logs/p12-mut.out`, spec `p12-mutations.txt`) — all seven caught:

  | guard reverted | the test that went red |
  |---|---|
  | a record's field renamed off its DDL column (`candidate_id` → `candidate`) | `test_the_row_records_field_names_are_the_ddl_columns` |
  | [c3] the vote's `candidate_id` forms validator | `test_the_vote_candidate_id_forms_roundtrip` |
  | the pick item's class tie (the SQL twin of `cast_pick_items_selection_mode_pick_kind_check`) | `test_the_pick_item_model_refuses_what_the_ddl_refuses` |
  | the pick item's target pair (the SQL twin of `cast_pick_items_target_pair_check`) | the same case |
  | a constant drifted from its CHECK — the upload states lose `SUPERSEDED` | `test_every_ddl_check_vocabulary_equals_its_constant` |
  | a constant drifted from its CHECK — the target kinds lose `SFX_LIB` | the same case |
  | [c10] the forecast's blocked-price rule | P8's `test_a_blocked_forecast_has_no_proposal_and_a_ready_one_carries_both` |

- **First-run corrections to the drafts** (a dry run in a pristine export): `ValidationError` is pydantic's;
  the replayed insert asserted the SQLSTATE on a raw (untranslated) error inside the transaction — now the
  typed `DuplicateSemanticKey` as it escapes it; a one-value CHECK (`slot = 'neutral'`) prints without
  `ANY (ARRAY[…])`; the "other" vote was first built with a tag naming another vote (which the model refuses)
  — now built valid and pointed at its own id; `CAST_V3_SLUGS` was not imported; the pick-item helper rendered a
  target key for one-part kinds only.

## P13 — the lock tracer's C tail

Commit: `8e76a3b` (its tree `97e601e` is byte-identical to the tree the mutation checks ran on — `wip/c1-p13`
`33590f3`, a scratch branch never merged). Three files: the tracer, the new test file, and one corrected assertion
in P9's test (below). **No C-T1 clause** — the base the lock-order tests of C4–C9 stand on. Note
§9.1–§9.2; LOCK-ORDER v1.4.1 §2 rank 4 and §7 (cited, not edited).

- **The edit — `X/lock_tracer.py`: twelve added lines and nothing else.** The seven `_TABLES_4` rows after
  `platform_posts: 4`, in LOCK-ORDER's own order, with C1's sub-ranks: `identity_locks` 5 (insert only, LO-6),
  `reference_versions` 6, `identity_lock_assets` 7, `characters` 8, `voices` 9, `voice_uploads` 10,
  `cast_pick_items` 11 (append-only, never locked). **All seven [c8]** — no partial registration, no waiver: the
  withdrawn v0.1 handling (one table left unranked behind a `# NEEDS RULING` comment) is a mutation below and goes
  red. LOCK-ORDER's LO-5 correction is as registered: `reference_versions` precedes `identity_lock_assets` (it wins
  over phase-C §10.1 (c)). **Untouched in that file:** `L27_GUARDED_TABLES` (LOCK-ORDER §3 has no C row — B5's
  fact-24 rule; fact 14), `KEY_ORDERED_TABLES` (no rank-4 table is key-ordered), and no K4 entry (fact 15).
- **One corrected assertion in P9's test — `X/integration/v3/test_cast_v3_store.py`
  (`test_the_store_takes_no_lock_under_the_tracer`).** Its live guard is the exact target list (`== ["season_tracks"]`),
  unchanged; beside it stood `assert all("cast_v3" not in event.caller …)` — **dead**: the tracer names a statement's
  caller innermost-out as `<short module>.<qualname> <- …` (`_caller_path`, `X/lock_tracer.py:377-392`), so a
  statement of the store's reads `store.CastV3Store._save_one <- …` and the package name never appears. It now
  asserts the one event is `hold_scope`'s own and none begins with `store.`; mutation row 10 proves it.
- **What the registration makes visible.** Before: an explicit lock on any of the seven was unranked and returned at
  the tracer's unranked line, so both V1 prelocks were untraced. Now each is a rank-(4, 6) acquisition checked
  under enforce mode for the first time: `create_lock`'s (`S/references/identity_lock.py:184-188`, taken after the
  season's episode set `:123-128` — P0.5 commit (2), `7d007c0`) and `_execute_change`'s
  (`S/references/service.py:1545-1549`). **The known inversion [c8] is not in this base:** on the two-episode season
  the real approval is clean under the real rows, and with the P0.5 correction reverted alone the same case fails as
  the tracer's own verdict (the mutation table's seventh row, its text quoted below).
- **Tests — `X/integration/v3/test_cast_v3_lock_order.py`** (new, 6 cases; the brief's six names unchanged):
  - `test_the_c_tail_is_ranked_after_platform_posts_in_lock_order_order` — the seven in `TABLE_RANKS` at
    `(4, 5) … (4, 11)`, ascending and consecutive, each after `platform_posts` `(4, 4)`, none `LEAF`;
    `v3_cast_documents`, `cast_pick_votes`, `botnoi_voice_catalog` and `provenance_records` absent; none of the eight
    in `L27_GUARDED_TABLES` or `KEY_ORDERED_TABLES`; `reference_versions < identity_lock_assets`; rank 5 (`jobs`)
    after the whole tail (B1's pattern, `test_lock_order.py`);
  - `test_a_reference_versions_lock_after_a_jobs_lock_is_an_lo1_breach` — **the negative control:** a job row (rank
    5) held, then `reference_versions` (4, 6) `FOR UPDATE` → `LockOrderViolation` matching `LO-1`. This is the
    breach the registration makes visible, and the reason C3's collector holds the season row before its job row and
    never prelocks a member;
  - `test_the_real_v1_approval_is_clean_under_the_ranked_c_tail` **[c8]** — first that the committed rows are the
    seven (no test-side patch), then the real `IdentityLocks.create_lock` through the references lane's
    `World.approve_episode` on a **two-episode** season (so the episode-set statement locks a row), enforce mode: no
    `LockOrderViolation`; the lock has its 12 members and the later episode is stamped;
  - `test_the_c_tail_writes_are_clean_under_the_documented_sequence` **[c9]** — the store's caller sequence as note
    §9.2 documents it, driven exactly: a reference insert (the season row, then the job row, the asset created in the
    caller's transaction, then the INSERT) and a lock insert (the scope's track, the season row and the approval row
    before the sorted member prelocks, `FOR UPDATE` first on the members, then the inserts) under enforce mode: no
    violation, **no event from either helper** (no `cast_v3` caller), and the event targets are exactly
    `seasons, jobs, season_tracks, seasons, approval_events, reference_versions` — every one the caller's own
    statement;
  - `test_the_documented_sequence_matches_the_actual_fk_definitions` **[c9]** — every single-column foreign key of
    `reference_versions`, `identity_locks` and `identity_lock_assets`, read from `pg_constraint`, equals
    `FK_PARENTS` of the two builders (7 pairs: seasons, assets; seasons, approval_events, episodes,
    reference_versions, identity_locks); each documented step names a real FK column, and the steps together name
    every FK — **so a new FK fails this test until the sequence names it**;
  - `test_the_two_v1_prelocks_are_clean_under_the_tracer` — the real `create_lock` (the Gate 2 approval) and an
    explicit change through `ReferencesService._execute_change` (K4's two writers) under the ranked tail: no
    `LockOrderViolation`; `reference_versions` at `(4, 6)` and not L27-guarded.
- **Red** — a pristine export of HEAD `341f333` (the tracer without the rows) with the final test file copied in
  (`run_export.sh p13-red4`, `rc=1 :: 4 failed, 3 passed in 13.60s`; `c1-logs/p13-red4.log`):
  - `test_a_reference_versions_lock_after_a_jobs_lock_is_an_lo1_breach` — **behavioural:**
    `Failed: DID NOT RAISE LockOrderViolation` (the unranked table is invisible to the tracer);
  - `test_the_c_tail_is_ranked_after_platform_posts_in_lock_order_order` and
    `test_the_real_v1_approval_is_clean_under_the_ranked_c_tail` — `AssertionError: identity_locks / assert None ==
    (4, 5)`; `test_the_two_v1_prelocks_are_clean_under_the_tracer` — `AssertionError: assert None == (4, 6)`. These
    three are **the missing registration itself** (the base's registry has no such row) — a failing assertion through
    `.get`, said here as what it is: the base lacks the rows, so the assertion cannot pass there. The real-approval
    case's own substance (no violation under enforce mode) cannot be red on the base by construction — the base is
    clean by omission — and its liveness is the mutation table's seventh row;
  - **the two [c9] pins and the store's no-lock case pass on the base** — no behavioural red there: the FK
    definitions are what they are, with nothing ranked the two writes emit no C-tail event, and the store takes no
    lock on the base either. Their liveness is rows 4–6 and 8–10 below.
- **Green and re-run** (`chain2.sh p13`, stop-on-failure, run by session 4 at 20:32–20:52Z on this tracer edit — the
  only production change of P13; the test file's later `.get` edit is in no batch's path): the new file → `6 passed` (re-run as
  `p13-new4` on the final file, with the store's no-lock case: `7 passed in 14.57s`); `tests/unit/test_lock_tracer.py` → `27 passed in 0.16s`; **the
  whole `tests/integration/v3/test_lock_order.py`** → `52 passed in 262.91s`; **the whole `tests/unit/references/`**
  → `73 passed in 137.32s` (it holds P0.5 (2)'s `test_v1_create_lock_order.py`, whose `ranked_c_tail` fixture patches
  the same seven rows — P13's case is the no-patch twin); `tests/integration/pipeline` → `53 passed in 668.29s`;
  `tests/integration/v3/test_b_t5_planning_role.py` → `15 passed in 56.39s`; `summary-p13.txt` ends `CHAIN DONE`.
  `make lint` → `All checks passed!` / `841 files already formatted`.
- **Mutation checks (L27)** — the detached scratch worktree `/tmp/claude-0/c1-basetemp/wt-p13` (`git worktree add
  --detach`, at `33590f3`, which holds this repository's objects); **the baseline passed there first** (`7 passed in
  14.99s`), then each guard reverted alone and committed (`c1-logs/p13-mut3.out`, spec
  `/tmp/claude-0/c1-stage/p13-mutations.txt`, runner `pkg_mut2.py` — a collection error counts as BROKEN, never as a
  red) — **all ten caught**:

  | guard reverted (alone) | the test that went red | its line |
  |---|---|---|
  | [c8] a C-tail row left unranked (`reference_versions`) — the withdrawn v0.1 handling | the ranked-order case; the LO-1 negative control; the two-prelocks case | `assert None == (4, 6)`; `DID NOT RAISE`; `assert None == (4, 6)` |
  | the LO-5 correction undone (`identity_lock_assets` 6, `reference_versions` 7) | the ranked-order case | `assert (4, 7) == (4, 6)` |
  | a C table added to `L27_GUARDED_TABLES` (`v3_cast_documents`) | the ranked-order case | `AssertionError: v3_cast_documents — assert 'v3_cast_documents' not in frozenset({…})` |
  | [c9] the reference sequence drops the asset parent | the FK-definition pin | `Extra items in the left set: ('reference_versions', 'asset_id', 'assets')` |
  | [c9] the lock sequence drops the approval parent | the same case | `Extra items in the left set: ('identity_locks', 'approval_event_id', 'approval_events')` |
  | [c9] the sequence names a parent no FK has (`assets` → `characters`) | the same case | `Extra items in the left set: ('reference_versions', 'asset_id', 'assets')`; `in the right set: ('reference_versions', 'asset_id', 'characters')` |
  | [c8] **the P0.5 correction reverted** — the episode set not locked at `:123-128` and locked `FOR UPDATE` after the member prelock | `test_the_real_v1_approval_is_clean_under_the_ranked_c_tail` | `lock_tracer.LockOrderViolation: lock-order violation [LO-1] in identity_lock.IdentityLocks.create_lock <- identity_lock.IdentityLockHook.on_recorded <- service.ReviewService._approve <- …` — `statement: SELECT id FROM episodes WHERE season_id = %s AND (id = %s OR (episode_number > 1 AND identity_lock_id IS NULL)) ORDER BY id FOR UPDATE` — `held: idempotency_records key=None mode=UPDATE waiting=True, seasons key=… mode=UPDATE waiting=True, episodes key=… mode=UPDATE waiting=True, reference_versions key=None mode=UPDATE waiting=True` |
  | the lock builder takes a lock of its own (a `reference_versions` `FOR UPDATE` inside `insert_cast_lock`) | the documented-sequence case | `[('reference_versions', 'locks.insert_cast_lock <- …')]` — the helper's own event, by the corrected filter |
  | the reference builder takes a lock of its own (inside `insert_cast_reference`) | the same case | the tracer refuses it first: `lock-order violation [LO-1] in references.insert_cast_reference <- …: reference_versions (rank (4, 6)) acquired while jobs … is held` — the exact breach note §9.2 names (a C-tail lock under a held job row) |
  | the store takes a lock of its own (a `jobs` `FOR UPDATE` inside `_save_one`) — P9's rule 1 | `test_the_store_takes_no_lock_under_the_tracer` (P9's, the corrected filter) | `assert ['season_tracks', 'jobs'] == ['season_tracks']`; the event's caller `store.CastV3Store._save_one <- store.CastV3Store.save_bundle <- …` |

- **The scratch worktree** `wt-p13` is removed with `git worktree remove` after the sweep (it is the report's own
  record until then); `wip/c1-p13` is never merged.
- **First-run correction (session 4 → 5):** the [c9] mutation "drops the asset parent" was first written as a
  replacement that swallowed its tuple's closing bracket — a `SyntaxError`, i.e. a collection error the first runner
  reported as SURVIVED. An error is not a red line: the replacement now deletes the element only, and `pkg_mut2.py`
  reports a collection error as BROKEN. The three registration assertions read `TABLE_RANKS` through `.get`, so the
  base's missing row is a failing assertion and not a `KeyError`. **A dead assertion found by the mutation
  evidence:** this file's own "no event from either helper" filter also matched `"cast_v3"` in `event.caller` and could
  never fire (the lock-builder mutation was caught only by the exact target list beside it); it now names the two
  helpers' qualnames, and the same dead filter in P9's store test is corrected (above).
- **Lock audit, P13's half** (the table in the closing sections): the rank-4 C tail is in the tracer as LOCK-ORDER
  §2 orders it; no C1 path takes a rank 5, 6 or 7 lock; the two typed inserts take none and document their FK
  parents; `v3_cast_documents` stays out of `L27_GUARDED_TABLES` (proposal 1). **No V1 violation under the ranked
  tail** in any re-run list: the one known inversion was corrected before P1 by P0.5 commit (2).

## The lessons table — L35+ (from B5's and B6's review, fix round and check)

L1–L34 are the brief's own list; each is proved by the test the brief names there (filled in per package below).
The new rows:

| # | Source — what was found | C1's requirement | Proof → package |
|---|---|---|---|
| L35 | B5 review `finalization.py:391` (fix `1afbfe3`) — a recovery read the FIRST stored output only | A reader that resolves "the current" one reads every candidate row and applies the rule — never the first or the highest alone: `current_cast_lock` chooses the newest **effectively approved** lock of the scope | `test_cast_v3_locks.py::test_a_lock_whose_approval_was_superseded_is_not_the_current_lock` → P11 |
| L36 | B5 review `finalization.py:553` — a derived artifact was built from continuity stored BEFORE the Revise | A builder compares against the rows **as they stand now**, never against a caller's or a document's claim: the lock builder reads each member's reference row; the reference builder takes the next version from the table | `test_cast_v3_locks.py::test_a_member_that_disagrees_with_its_reference_row_is_refused` → P11 |
| L37 | B5 review + check `season_rules.py:363` — one effect authorized several changes, and past its day | An authority is spent by exactly one use and inside its bounds: a `CastLockV3` document authorizes exactly one lock row (its `approval_event_id` and `cast_lock_hash` must equal the body's; its id is keyed by the revision) | `test_cast_v3_locks.py::test_a_document_whose_approval_event_or_hash_disagrees_with_the_body_is_refused` → P11 |
| L38 | B5 check `season_rules.py:748` — an unrelated Revise changed another pack's severity | One scope's read never answers from another scope's rows: scope-owned streams both ways | `test_cast_v3_store.py::test_a_read_in_the_wrong_scope_answers_none_both_ways`; `test_cast_v3_locks.py::test_two_scopes_of_one_season_resolve_independently` → P9, P11 |
| L39 | B5 check `bible_revision.py:279` — two stored forms rendered identically and the valid one was refused | Two distinct tuples never render to one key, and a comparison runs on stored values: `cast_ref_key` refuses a colon in a part; the store's read compares the row's own columns | `test_v3_cast_contracts.py::test_cast_ref_key_refuses_a_part_containing_a_colon`; `test_cast_v3_store.py::test_a_sealed_payload_stored_under_the_wrong_row_version_is_a_conflict` → P8, P9 |
| L40 | B5 fix `core/jobs.py:435` (`d11a959`) — a committed (historical) approval satisfied a "live approval" check | A check for "this authority" proves identity with the thing itself, not its existence | `test_cast_v3_locks.py::test_a_document_whose_approval_event_or_hash_disagrees_with_the_body_is_refused` → P11 |
| L41 | B5 fix `story_lock_view.py:738` (`4650248`) — a read model recomputed what it should have read persisted | A reader reports the **persisted** document and compares with it; it never recomputes membership from other rows | `test_cast_v3_locks.py::test_a_persisted_membership_that_disagrees_with_the_body_is_a_conflict_on_read` → P11 |
| L42 | B5 review [SHOULD-FIX] `test_b5_end_to_end.py:267` — an assertion that never ran on the composed path | Every refusal case first proves its positive row exists, and every lookup case's V3 lock is real (built through `insert_cast_lock`) | every DDL case's positive insert and row counts → P1–P7; the lookup cases → P11 |
| L43 | B6 review `production.py:564` — a pin resolved against a registry the production app never seeded | Nothing C1 defines needs a composition step (N4) | `test_c1_crossing_register.py::test_c1_the_source_diff_is_exactly_the_listed_files` → P14 |
| L44 | B6 review `production.py:503` — a generic path stood in for the package's own | Every reader has one implementation per arm and never falls through to a generic one: the version-tagged reader dispatches on `workflow_version` | `test_cast_v3_locks.py::test_the_version_tagged_reader_dispatches_on_workflow_version` → P11 |
| L45 | B6 review `plan_episode.py:500` — pre-existing in-flight state after an upgrade; the 1 Dec date bomb (`f61ed42`, a literal date against the wall clock) | Migrations do not disturb pre-existing rows (the V1 `LockView` before and after); C1's tests compare no literal date against the wall clock — every timestamp is written, then read back | `test_migrations.py::test_c1_0090_populated_v1_v2_upgrade` → P6; the 0087/0089 DDL cases → P3, P5 |
| L46 | B6 review `v3_story_ui.py:712` — a refusal lost the operator's draft | A refusal loses nothing already written and leaves nothing partial | `test_cast_v3_store.py::test_a_bundle_rolls_back_whole` → P9 |
| L47 | B6 review `v3_story_forms.py:253` — replay validated against the LATEST round instead of the original | A replay is judged against the stored identical record: a strict duplicate is a `Conflict`, never a second row and never a silent success | `test_cast_v3_store.py::test_save_bundle_refuses_a_replayed_bundle_and_writes_nothing` → P9 |
| L48 | B6 review `v3_story_forms.py:178` — a forged field accepted server-side | The untyped path is refused by the database itself: the 0090 triggers refuse by direct SQL | `test_migrations.py::test_c1_0090_v1_lock_shape_is_still_required` and its three siblings → P6 |
| L49 | B6 review `v3_story_ui.py:775` — an optional dependency disabled an independent path | C1's readers import B1's store and B5's resolver and need no composition | N4's test → P14 |
| L50 | B6 review + check `v3_progress.py:610` — an invalid stored intake escaped one route's handler and was masked by a later valid read | **Every** reader of a stored document validates it and answers a typed error — a schema-invalid stored payload is a `Conflict` from `CastV3Store.read` for each of the four slugs, never an escaping `ValidationError` | `test_cast_v3_store.py::test_a_schema_invalid_stored_payload_is_a_typed_conflict_for_every_slug` → P9 |
| L51 | B6 review `_v3_story_waits.html:37` — in-flight work shown as blocked | Does not apply: C1 projects no job state and renders no UI | — |
| L52 | B6 review + check `demand_list.py:293` — a prop's states and holders collapsed into one demand | Carried in P0.5 commit (1) (the 1 Dec ruling) | `test_v3_demand_list.py::test_a_prop_used_in_two_states_lists_each_states_exact_scenes` → P0.5 |
| L53 | B6 check `v3_story_ui.py:597` — the new defensive path itself dereferenced a missing record (a 500) | Every new reader handles a missing row by name — never an unguarded dereference: a missing cast-lock document, a missing season, an unregistered model are typed refusals | `test_cast_v3_locks.py::test_a_missing_or_mismatched_cast_lock_document_is_refused`; `test_cast_v3_store.py::test_an_unknown_scope_is_not_found` → P9, P11 |
| L54 | B6 check `v3_story_forms.py:217` — a NEW guard broke the replay of a recorded success | The three new V1 lookup guards change no existing V1 result: success and the typed missing-lock results are unchanged | `test_v1_lock_lookups_references.py::test_a_v1_lock_still_renders_and_claims` and its missing-lock case; the unedited `X/unit/qa/test_comparison_canon_anchors.py:84`, `:97` → P11 |
| L55 | B6 review [SHOULD-FIX] `test_b6_end_to_end.py:1044` — a scope pin against an old base fails on later authorized work | C1's own scope pins take two base constants and **name every authorized non-C1 change** (P0.5's files), so authorized work never reads as drift — and B6's scope test must stay green through P0.5 | `test_c1_crossing_register.py::test_c1_the_source_diff_is_exactly_the_listed_files`; B6's `test_b6_end_to_end.py::test_the_b6_diff_touches_only_its_listed_files` (read at P0.5) → P14, P0.5 |
| L56 | B5's verify red (`DECISIONS.md` 29 Nov) — a child on the wall clock against the parent's test clock; B6's date bomb (`f61ed42`) | One clock per test; no wall-clock comparison | does not apply by construction to C1 (no child process, no scheduler); the one subprocess C1 runs (`make contracts` in the export) is clock-free → P8 |


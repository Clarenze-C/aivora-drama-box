# Drama Box microdrama handoff — updated 4 December 2026 UTC

## CURRENT — read this first (11 Nov 2026 18:35Z, Opus orchestrator session 21694f19, final handoff)

Everything below this section is history. This section is the live state.

### RESUME HERE: 4 Dec 19:40Z (Opus session 2d47642d; operator away until ~06:00Z 5 Dec, FULL AUTONOMY)

**State.** Phase C is building, one package at a time, on the autonomy rule (ship and card; a data-loss path gets one
extra round).

| Package | Head | Shipped | Open findings carried forward |
|---|---|---|---|
| B6 | `feat/b6-tabs` @ `f61ed42` | 2 Dec 06:28Z, ship-and-card | 5 BLOCKING → C1 P0.5 (4 fixed in `71cc7e3`; `production.py:564` stays phase G) |
| C1 | `feat/c1-records` @ `59c60c7` | 4 Dec 08:44Z, ship-and-card | 1 BLOCKING (`cast_v3/store.py:116`) → C2 P0.5, fixed in `c9c0fee` |
| C2 | `feat/c2-items` in `.scratch/c2-items` | building since 18:39Z (chain `dramabox-c2`) | — |
| C3 | `feat/c3-runtime` in `.scratch/c3-runtime` (made by `pkg-next.sh c2 c3`) | brief waits for C2's review | — |

C1's route: build 2 Dec 06:28Z → 3 Dec 05:09Z (`877457f`). Verify stopped on its 2 h cap, which was raised to 4 h. The
re-run had one red, a test race that predates C1 (T10); the operator waived it once and the oracle was fixed
(`d68a61f`). Review NO-GO with 7 BLOCKING; the fix (`308eaaa`, `0c810ca`, `59c60c7`) closed all 7. verify2 was green
with no waiver (v3+contract 2322 passed in 2:12). Check 08:43Z: 1 new BLOCKING, from the fix (DECISIONS 4 Dec 16:45Z).

C2's brief: GLM draft 17:17Z → Codex critique 17:22Z NO-GO (13 BLOCKING, 1 SHOULD-FIX) → revise 18:39Z applied all
14 (note v0.2). Its eight open rulings keep the built defaults (DECISIONS 4 Dec 19:35Z). At 19:30Z the build had
committed P0.5 and P1 (2 of 7 steps).

**Running.**
- Unit `c2-pipe` (`pkg-next.sh c1 c2`) runs `dramabox-c2`: build → verify → scope → review → fix → verify2 → check.
- Unit `c3-pipe` (`c3-pipe.sh`) waits for `chains/c2/REVIEW.md` (or C2's end). Then:
  1. GLM drafts `C3-design-note.md`, `c3-build-brief.md` and `chains/c3.toml` (`c3-brief-draft-brief.md`).
  2. One Codex critique (`codex-c3-brief-critique-brief.md`; C3 is "Critiqued first": money, locks).
  3. GLM revise (`c3-brief-revise-brief.md`).
  4. `pkg-next.sh c2 c3` builds C3 once C2 ships or ends with exit 3.

  C3's briefs forbid touching ARISA's real `vertex-generation.lock` or anything under `arisa/`, and forbid any live or
  paid call.
- Logs: `journalctl -u c2-pipe -o cat | grep '^\['` (same for `c3-pipe`).

**Next.**
1. When `dramabox-c2` ends: accept-read `c2-build-REPORT.md` and `chains/c2/REPORT.md`. On exit 3, apply ship-and-card;
   C3's P0.5 reads `chains/c2/CHECK.md` itself.
2. If `c3-pipe` exits 4 ("orchestrator decides": a draft not DONE, a critique with no VERDICT, or the revise under
   NEEDS RULING), rule, then relaunch.
3. C1 report item (b): three LOCK-ORDER documentation proposals (a §3 row for `v3_cast_documents`, the stale K4 text in
   §5, the `voices`/`characters` UPDATE note for rank 4). Apply them in a doc round. Items (a) and (c) asked for MC
   cards; none filed (operator rule 30 Nov). They stay recorded in `phase-c-v05-REPORT.md` and B6's `FIX1_FINAL.md`.
4. Host: disk 88% (24 GB free) on 4 Dec. systemd logs "Failed to add … inotify watch descriptor … No space left on
   device" for transient units (1,424 in 24 h): an inotify limit, not the disk. The units still ran.

**Housekeeping:** as in the 2 Dec section below. The `.bak*` copies, the stray `v3/workflow/` folder and the 24 Nov
operator items are unchanged.

### RESUME HERE (superseded): 2 Dec 23:50Z (Opus session 2d47642d; status refresh, nothing re-ruled)

**State.** Phase A is done (22 Nov), T031 is closed (27 Nov), and phase B has shipped: B1 to B6, all on the autonomy
rule above. Phase C is building. Order (SPEC-v3 §15): C → D → E → F → G.

| Package | Head | Shipped | Open findings carried forward |
|---|---|---|---|
| B5 | `feat/b5-lock` | 29 Nov 20:15Z, ship-and-card | 4 BLOCKING (#570–#573) → B6 P0.5 |
| B6 | `feat/b6-tabs` @ `f61ed42` | 2 Dec 06:28Z, ship-and-card (`c1-pipe`) | 5 BLOCKING in `chains/b6/CHECK.md` → C1 P0.5 (`71cc7e3`). The production worker's story handlers stay phase G (DECISIONS 1 Dec 07:55Z) |
| C1 | `feat/c1-records` in `.scratch/c1-records` | building | — |

B6's route there: build 30 Nov 21:25Z → review NO-GO with 10 BLOCKING → fix `ca296e3` closed 8 → verify2 hit two red
herrings: a date bomb (`f61ed42`, Flash) and load timeouts (re-run unchanged). Check 2 Dec 06:20Z: 5 BLOCKING still
open.

**Running.**
- Unit `c1-pipe` (`pkg-next.sh b6 c1`) runs ai-chain `dramabox-c1` (L, GLM-5.4 xhigh), started 06:28Z from `f61ed42`.
- P0.5 (`7d007c0` V1 lock order, `71cc7e3` B6 carry-over + demand-list `prop_states` #571) and P1–P13 (migrations
  0085–0091, contracts, store, references, locks, records, lock tracer) are committed. P14, the crossing register,
  is the last package; at 23:40Z it was running.
- The build hit the z.ai window 4 times on 2 Dec (07:11, 09:04, 14:50, 20:56Z) and resumed after each reset.
- **3 Dec:** the build finished 05:09Z (head `877457f`). Verify stopped 08:53Z on its own 2 h cap (v3+contract at
  77%, 1806 passed, 0 failed; everything else green). `c1.toml` raised to 14400; verify re-running since 16:32Z
  (unit `c1-pipe`, `c1-rerun-pipe.sh`; DECISIONS 3 Dec 16:30Z). Expect ~4–5 h of verify, then Codex review.
- **4 Dec:** the re-run ended 3 Dec 20:22Z: 2311 passed, 1 failed, a test race that predates C1
  (`test_reserve_races_amendment_raise_between_two_reserves`, 1/10 on the B6 base). Operator ruling: waive it once and fix
  the oracle (`d68a61f`; DECISIONS 4 Dec 02:40Z). The chain resumed 02:49Z and is in the Codex review (unit `c1-pipe`).
- Then: verify → Codex review → one fix → one check (round budget). Report: `v3-workflow/c1-build-REPORT.md`.

**Next.**
1. When `dramabox-c1` ends: accept-read `c1-build-REPORT.md` and `chains/c1/REPORT.md`; exit 3 → ship-and-card,
   leftovers into C2's P0.5.
2. Draft C2 (GLM brief → one Codex critique → revise). C2 reads the demand list; #571 landed in C1 P0.5.
3. Host load: verify2 runs have flaked under load ~20–32 on 8 CPUs (syncthing ~90%, MT5, VS Code server). The CPU
   watchdog killed this Opus session at 23:37Z (its `claude` exemption misses the full path); operator fix pending.

**Housekeeping.**
- Docs for B2–C1 (briefs, reports, chain outputs, T031 fix4–fix6) were committed on `feat/microdrama-m0-m4` on 2 Dec,
  and the branch is pushed. Code for B2–C1 lives only on the local package branches (`feat/b6-tabs`,
  `feat/c1-records`); `feat/microdrama-m0-m4` is not fast-forwarded past B1.
- Not committed: `.bak*` copies, and the stray `docs/microdrama-system/v3/workflow/` (3 files, from a path typo; move
  them into `v3-workflow/` or delete).
- Operator items from 24 Nov, not re-checked on 2 Dec: Codex app-server version, the `models.json` build-luna diff,
  the Joey-method "never embedded" ruling before any live run, and `ENABLE_TOOL_SEARCH=false` in the build role.

### RESUME HERE (superseded): 24 Nov 18:05Z (Opus session 63a3d0ba; operator driving 8 h, FULL AUTONOMY for phase B from 16:20Z)

**Autonomy rule (DECISIONS 24 Nov 16:20Z).**
- B packages: a BLOCKING finding still open after the check means "ship and card". The exception is a data-loss path,
  which gets one extra round and then ships and cards.
- T031 (money path): one more scoped round if needed. Run 3 stays inside the $8 cap, on one secure A40.

**Running units.** Read each log with `journalctl -u UNIT -o cat | grep '^\['`. Scripts are in `.scratch/orchestrator-scripts/`.

| Unit | What |
|---|---|
| `t031fix6-pipe` (`t031-fix6-pipe.sh`) → `t031fix6r-pipe` (`t031-fix6r-pipe.sh`) | **25 Nov 17:54Z:** fix6 built (`9f45eec`, `t031-fix6-REPORT.md` accepted: F1 option b, F2 incident `PROVIDER_BILLED_AFTER_TERMINATION`, F3 guard + audited `--stop-running`). Its `make check` failed on ONE test: the fix5 rehearsal stops at billing-settle (`PENDING_PROVIDER_FINALITY`), which is run 4's pre-flight gate. `t031fix6r-pipe` has GLM fix that regression (`t031-fix6-regress-brief.md`, M, after the 19:28Z z.ai reset), then resumes the fix6 chain at verify → review → fix → check. Wind-down sequence: `t031-fix6-REPORT.md` "Wind-down on the paid DB". **Before that:** T031 is blocked at admission (DECISIONS 25 Nov 06:55Z). Run 3's pod was killed at 01:13Z by Opus's loop sweep (incident 02:55Z). Run 4 (`t031-run4.sh`, experiment `45ea8677` sealed) stopped at rehearsal: the parked cbbc3794 + d78f5b77 hold the whole $4 storage pot and can't be wound down by the current code. fix6 chain (F1 resolve a SUBMITTED op once its source is verified gone; F2 ingest buckets billed after a too-early termination; F3 CLI sweep guard) queued from 06:52Z. After it ships: accept-read `t031-fix6-REPORT.md`, wind down both experiments with the CLI, make the 2,316 µUSD storage→recovery transfer (operator-approved), then `systemd-run --unit t031-run4 -p CPUQuota=45% -p MemoryMax=6G ... t031-run4.sh`. No pods are running (RunPod checked 02:58Z). **26 Nov 01:15Z:** regression fixed in the harness only (`384b69c`, `t031-fix6-regress-REPORT.md`: the rehearsal's fake RunPod echoed the asked window as one bucket; prod untouched). Chain verify green; Codex review NO-GO, 7 BLOCKING (6 prod on F1/F2/F3, 1 test); the fix round waits on z.ai admission (5h window projected >90%, reset 05:30Z). Run 4 stays held until the check; any BLOCKING still open → operator (money path). No pods running (list-pods 01:13Z). **26 Nov ~16:30Z:** fix6 shipped by operator ruling with 2 BLOCKING carded (#550, #551; DECISIONS 26 Nov). Wind-down done on the paid DB: `d78f5b77` and `cbbc3794` BILLED/CLOSED (MATCHED vs RunPod); 2,316 transfer done. **Run 4 launched** (`t031-run4` unit, experiment `45ea8677`). **26 Nov 17:00Z: run 4 at SCREEN_REVIEW**, cleanup VERIFIED, no pods (pod `s69xw2vlrw5osq`, A40 SECURE $0.59/h, 16:29–~16:56Z, gpu_ms 1,572,045). S01-R1, S03-R1, S07-R1 SUCCEEDED (480×832, 24 fps, 5.2 s; hashes match). Copies for Pass A in `/root/AIVORA/media/samples/t031-run4/`. Next: operator Pass A → `record-screening`; billing guard check ~19:05Z; full phase only on operator go. **27 Nov 01:00Z: T031 CLOSED** (operator): Pass A FAIL recorded on staging (S03/S07), but Thai speech confirmed correct — the T031 risk is answered; no run 5/full phase. Run 4 billing MATCHED vs RunPod (262,553). Staging quality deferred to the directing line (DECISIONS 27 Nov). |
| `b2b3-pipe` (`b2b3-pipeline.sh`) | B2 fix2 is done: its check left 7 BLOCKING open, so B2 shipped under "ship and card" at `b5f15a4` (DECISIONS 20:55Z; cards #514–517; five of the fixes go to B4 package P0.5). **B3** (`chains/b3.toml`, L) built in `.scratch/b3-bible` (P1–P6, verify passed 08:58Z 25 Nov). Codex review 08:59Z: **NO-GO, 4 BLOCKING** (lock_gate.py:212 prompts unregistered on Approve; handlers.py:681 reconciler fake gateway; tiers.py:222 duplicate extras keys; bible.py:799 round-2 advance on LOCKED). Fix round done; the scoped check (19:43Z) left 3 BLOCKING open → **B3 shipped under ship-and-card** (DECISIONS 25 Nov 19:50Z, card #527); the three fixes are B4's **P0.6**. |
| `b4-pipe` (`pkg-next.sh b3 b4`) | B4 brief drafted 10:57Z and accepted by Opus (DECISIONS 25 Nov 11:00Z): `b4-build-brief.md` P0 note + P0.5 (B2 carry-over) + P1–P8, `chains/b4.toml` (L). B4 builds from `feat/b3-bible` once B3 ships, or ship-and-card on exit 3. **26 Nov 01:15Z:** B3 shipped (ship-and-card); B4 chain started 19:47Z from `46637e0` but its L build has waited on z.ai admission ever since (SFW/ICT jobs in other sessions filled the window); retry at the 05:30Z reset. **27 Nov 17:10Z:** build done 14:26Z (P0.5–P8, 4 GLM windows), verify green 16:26Z, Codex review NO-GO: 9 BLOCKING (all prod: rate-limit→WAITING_PROVIDER, accepted-call double submit, critic-off settlement, join ledger trusts SUCCEEDED, stale predecessor, critic schema, cast/location key clash, whitespace dialogue, proposal ordinal), 2 SHOULD-FIX → cards #564/#565. Fix round running since 16:32Z. **28 Nov 03:55Z: B4 SHIPPED (ship-and-card)** at `73cd50e`: fix closed 6 of 9; 3 non-data-loss BLOCKING → cards #566–#568 + B6 P0.5 carry-over. **B5 building** from `73cd50e` since 22:50Z: P1–P5 committed, P6 next. |
| `b5`/`b6-pipe` | **29 Nov 20:15Z: B5 SHIPPED (ship-and-card)** at `feat/b5-lock` head: verify fix `92f6b9e` (clock in the kill test), review 8 BLOCKING, fix closed 4; 4 left → cards #570–#573 + B6 P0.5. **B6 building** next (brief ruled: NR-1 default, NR-2 option A). |
| `c1-pipe` (`c1-pipe.sh` → `pkg-next.sh b6 c1`) | **28 Nov 12:15Z:** Phase C prep. Waits for B5's build step, then GLM drafts the C1 note + brief + `chains/c1.toml`, one Codex critique, GLM revise; then C1 builds from B6's shipped head (DECISIONS 28 Nov 12:15Z). |

**Next.**
- **B5:** unit `b5-pipe` (`b5-pipe.sh`, started 25 Nov 17:08Z): GLM drafts `b5-build-brief.md` + `chains/b5.toml` and refreshes `B5-design-note.md` to v0.5 (facts only) → one Codex critique (`codex-b5-brief-critique.md`) → GLM applies it under the Opus standing ruling (`b5-brief-revise-brief.md`) → **brief accepted 21:00Z** (15 critique findings applied; OR-1..OR-5 ruled by Opus, DECISIONS 25 Nov 21:00Z) → now in `pkg-next.sh b4 b5`: waits for B4's review, builds `feat/b5-lock` when B4 ships.
- **B6:** builds on **B5**, not B4. Tab 3 carries the STORY LOCK gate buttons and the TIER-targeted Revise (spec §10), and B5 builds those. A5's shell is already in the lineage (`d9c129d`). Unit `b6-pipe` (`pkg-next.sh b5 b6`, started 25 Nov 17:09Z; BR map has `[b5]=b5-lock`; `b6-brief-draft-brief.md` written) drafts B6 when B5's review exists and builds `feat/b6-tabs` when B5 ships. The B5 brief has a "What B6 needs from B5" section.
- **Cards filed:** #506–508 (ai-route), #511–513 (B2 SHOULD-FIX and test oracle).

**Operator.**
- Push `feat/microdrama-m0-m4`, where B1 is fast-forwarded, local only.
- Pass A on T031 run 3's screen outputs.
- Codex app-server is still on 0.164.0.
- Another session left a `models.json` diff (build-luna).
- The Joey-method "never embedded" ruling, before any live run.
- Keep `ENABLE_TOOL_SEARCH=false` in the build role? It works around z.ai 1210 (memory note).

### RESUME HERE (superseded): 22 Nov 17:05Z (Opus session 63a3d0ba; Opus reset 15:59Z, week 0%; operator: routing only, keep Opus quota)

**State.** Phase A is complete and integrated: `feat/v3-integrate2` at `9757d42` in `.scratch/v3-integrate2`. A6c's
Flash fix `faffa8d` (on `feat/a6c-prod`, closes `production.py:588`) hit one merge conflict in `notifications/sender.py`,
because v3-cards' #475 fix touched the same code. Nothing is pushed. Phase order (SPEC-v3 §15): B → C → D → E → F → G.
The **D spec is deliberately last**: it needs T031's real Pika results, which are operator-gated (token, A40, auth, live run).

**Running: unit `s22-driver`** (`.scratch/orchestrator-scripts/s22-driver.sh`). Log:
`journalctl -u s22-driver -o cat | grep '^\[s22\]'`.

| Lane | What | Output |
|---|---|---|
| L1 | ai-chain `dramabox-a6c-merge` (S, `a6c-merge-build-brief.md`): GLM resolves the sender.py conflict so both #475 and the A6c fix hold. The Codex review is scoped to the remerge-diff, plus the one check of `faffa8d` (`chains/a6c-merge-review.md`). Then, only if the LOCK-ORDER check says F1 CLOSED: ai-chain `dramabox-k4-lockfix` (M, `k4-lockfix-build-brief.md`): id-ordered FOR UPDATE prelocks in `create_lock` / `_execute_change`, the same worktree. | `chains/a6c-merge/`, `chains/k4-lockfix/` |
| L2 | Codex check of the 4 applied LOCK-ORDER v1.4 fixes only (`codex-lock-order-v14-check-brief.md`) | `codex-lock-order-v14-check.md` |
| L3 | Opus phase B review, **resume** (`opus-review/brief-B2.md`): keeps OB-1/OB-2, new baseline `9757d42`, checks against v1.4 ranks, aims CUTs at the pilot | `opus-review-phase-B.md` (pre-resume copy `.bak-20261122`) |

AT-8 waiver units: `at8-s22-*`, `at8v2-s22-*`.

**Rulings this session.** K4 (LOCK-ORDER v1.4 §5) gets fixed now, before Phase C, because C9 reuses the V1 identity lock.
GLM was idle anyway.

**Next, in order:**
1. ~~L2 → accept LOCK-ORDER v1.4~~ **DONE 17:10Z**: Codex check GO (4/4 closed, none new). `LOCK-ORDER.md` is now v1.4,
   ACCEPTED (`1e19819`); v1.3 copy in the session scratchpad. K4 stays open until the K4 lockfix ships, which starts after
   the A6c merge.
2. **Phase B review DONE 22 Nov 17:14Z**: SOUND WITH FIXES (4 BLOCKING, 8 SHOULD, 4 CUT, 1 OPERATOR). Operator rulings
   are recorded in DECISIONS "Phase B" (22 Nov): OB-12/13/14 cut (extension → post-pilot B7), OB-15 KEEP, OB-16 (a).
   **Unit `b-v07-apply`** (GLM, `phase-b-v07-brief.md`) writes B v0.7 + `phase-b-v07-REPORT.md`, plus LOCK-ORDER 1.4.1 rows
   for OB-1/OB-2. On `PHASE B v0.7: DONE`: accept-read the report, commit, then GLM drafts the B1 build brief + chain.
3. **A6c merge SHIPPED 22 Nov 20:20Z** (`0edddf0`; Codex GO; full verify green). **K4 lockfix** chain started 20:20Z.
4. **Branch (operator 22 Nov: merge and push).** `feat/microdrama-m0-m4` has 273 commits `feat/v3-integrate2` lacks: T031
   R5 run-readiness (~10k lines) plus the reaper. Git reports a conflict in `contracts/examples/v1/manifest.json`. **Unit
   `s23-m0m4`** waits for K4 to ship, creates `.scratch/v3-m0m4` (`feat/v3-m0m4`), and runs ai-chain `dramabox-v3-m0m4`
   (`v3-m0m4-build-brief.md`): one merge, generated contracts regenerated, full `make check` + pilot + v3-pilot, and a Codex
   review scoped to the remerge-diff. When it ships, the orchestrator fast-forwards `feat/microdrama-m0-m4` (a docs-only
   merge if needed) and pushes. Phase B builds from that head.
5. **Operator:** when to run T031's live Pika run, which unblocks the D spec.

### RESUME HERE (superseded): 19 Nov 02:00Z (Opus session bd3ac012; Opus off pace, so this session only routed)

**What happened overnight.**
- A3 ship head `3020124`: the gate (`a3-gate2`) is **red**: 3,259 unit passed and 1 failed,
  `test_t031_h2b_lf_luna.py::test_l1_l2_shot_scoped_costume_change_stages_and_binds`
  (`EffectDenied: native staging requires the current canonical sample job/hold`). It was green at
  `86f6e2e`, so an A3 fix commit turned it red. Contract, integration and pilot did not run.
  **A3 is not accepted yet**, and the `a3r6-*` docs stay uncommitted.
- A4 built `3020124..e8ceefd` (4.5 h). The chain stopped at verify (exit 4) on 1 contract failure:
  `test_states_routes_jobs.py::test_job_specs` (`len(JOB_SPECS_BY_TYPE)` 30 vs `len(JOB_SPECS)`
  23). A4's verify never ran `tests/unit`.
- Opus review C is DONE. Review B is half written (`IN PROGRESS`): it hit the 5h limit, and the
  pace rule then refused it 36 times.

**Now running as systemd units** (scripts in `.scratch/orchestrator-scripts/`):

| Unit | What it does | Log lines |
|---|---|---|
| `a4-verify-fix-chain` | Flash fixes both reds (`a4-verify-fix-brief.md`, falls back to `build`). Then it reopens `dramabox-a4` at verify: state backed up to `dramabox-a4.json.pre-a4vf`, verify set to pending, `after_build` set to the new head. Then it resumes the chain. `a4.toml` verify now includes the full `tests/unit` (timeout 7200 s). The review is still held until 20 Nov 10:40Z. | `[a4vf]`, `[a4-chain]` |
| `a5-pipeline` | GLM drafts `a5-build-brief.md` and `chains/a5.toml` (`a5-brief-draft-brief.md`). It waits for A4's verify to pass, then creates worktree `.scratch/a5-ui` (`feat/a5-ui`) from A4's head and runs ai-chain `dramabox-a5`. The A5 review is also held until 20 Nov 10:40Z. | `[a5]` |
| `v3-opus-review-b3` | Phase B Opus review under the normal pace rule, retried every 30 min for up to 60 h. On pace again around 20 Nov 01:00Z if no other session uses Opus. | `[opus-review]` |

```bash
journalctl -u a4-verify-fix-chain -o cat --no-pager | grep -E '^\['
journalctl -u a5-pipeline -o cat --no-pager | grep -E '^\['
journalctl -u v3-opus-review-b3 -o cat --no-pager | grep -E '^\[' | tail -2
python3 ~/.claude/scripts/ai_chain.py status
```

**Next session, in order:**
1. If `[a4vf]` says NEEDS RULING: read `a4-verify-fix-REPORT.md` and rule on it.
   If the A4 verify passes, `tests/unit` is green at the A4 head, which covers A3's red too. Then
   accept A3, using the same head for the gate (`a3-gate-sha.sh <sha>` for contract, integration
   and pilot), and commit the `a3r6-*` docs.
2. **A5 was pipelined on A4's pre-review head** (the "judgment call" in the 18 Nov notes, taken for
   speed). If A4's review leads to a fix round, rebase `feat/a5-ui` onto A4's fixed head before
   A5's fix round or merge.
**04:40Z update.** The A4 verify fix is DONE (`ec6b96c`, Flash): A4's chain is re-running verify, and A5 has been building
since 03:50Z. Units `a6a-pipeline` and `a6b-pipeline` (`pkg-pipeline.sh`) draft the A6a/A6b briefs, then build
in `.scratch/a6a-outbox` and `.scratch/a6b-scheduler` on `ec6b96c`. Migration ranges: A5 0037–39,
A6a 0040–49, A6b 0050–59. Their builds queue behind the z.ai peak cap (one job from 06:00 to 10:00Z).
Merge order later: A4 (after review) → A5 → A6a → A6b, rebasing each onto the previous one; each report lists
its "Shared-registry edits".
**09:30Z update.** A5 hit the z.ai 5h limit at 07:02Z with P1–P7 committed (`dd5154c..93c69a8`). Its chain resumes
the build when it next gets a slot (peak ends at 10:00Z; it may wait for the 12:55Z reset). A6a has been building
since 07:54Z. A6b's chain was paused, still `waiting`, and handed to unit `a6b-pipeline2`, which resumes it only after
A5 restarts. A4's second verify: unit 3,260/3,260; v3+contract 811/812. The one failure is the AT-8 timing flake
`test_at8_isolation_two_processes_serve_their_own_queues` (QUEUED vs RUNNING at load 27; 3 of 5 runs pass alone; card #423).
The orchestrator's override was blocked, and the operator chose a full re-run on a quiet host: unit `a4-verify-rerun`
starts it after 21:00Z when no Drama Box build is running and load5 < 14, or at 02:00Z at the latest.
If it flakes again, bring it to the operator.
**C v0.5 is ACCEPTED and committed** (20/20 applied). Its cross-phase requests (B ×2, A4 adoption call,
LOCK-ORDER ruling, V1-LOCKFIX build order, master errata, 2 cards) are in `phase-c-v05-REPORT.md` →
handle them with LOCK-ORDER v1.4 and the B v0.5 job.
**20:40Z update (Opus session 4c1e37ef, routing only).** All four builds are done, and all four chains stopped at verify
(exit 4). A4, A5 and A6a each have the same single red: the AT-8 flake (A5: unit 3,324 green, v3+contract 868/869;
A6a: 3,279 green, 858/859). A6b's red was a false red: its marker check read `head -8` but the marker sits on
line 9, so `a6b.toml` now reads `head -12`. Unit `v3-verify-queue` (`v3-verify-queue.sh`) waits for `a4-verify-rerun`'s
verify to end, then reopens and re-runs verify for A5 → A6a → A6b one at a time (load5 < 14 and no Drama Box build, at most
30 min of waiting each; state backed up to `*.json.pre-rerun`). Each chain then waits for its review at 20 Nov 10:40Z.
Log: `journalctl -u v3-verify-queue -o cat | grep '^\['`. If AT-8 flakes again on the quiet host → operator.
**01:35Z 20 Nov update: OPERATOR RULING (20 Nov): when AT-8 is the ONLY red in a verify, waive it (card #423)
and advance the chain to review.** Quiet-host re-runs: A4 green (unit 3,260, v3+contract 812/812) and A5 green (3,324;
869/869), both waiting for review. A6a failed AT-8 again (858/859, load5 8 at start). An A/B run of AT-8 alone at
load ~22 failed 3/6 on the A4 head and passed 6/6 on A6a, so the flake is about load and not caused by A6a. Unit
`at8-advance-a6a` (`at8-advance.sh`) checked that the last command's only red was AT-8, marked verify done with
`at8_waived`, backed the state up to `*.pre-at8`, and resumed the chain. A6a is now waiting for review. Unit
`at8-advance-a6b` does the same for A6b if its verify (running since 00:42Z) ends red on AT-8 alone; any other red
leaves it stopped for the operator. All four reviews open 20 Nov 10:40Z (Codex reset 10:31Z). A3 can now be
accepted on the A4 head `ec6b96c` (unit green): unit `a3-gate-ec6b96c` runs `a3-gate-sha.sh ec6b96c` once A6b's
verify ends. Result is the last line of `.scratch/a2-gate/.scratch/gate/a3-keyids.log`. If the gate is green (or AT-8
is its only red, per the ruling), accept A3 and commit the `a3r6-*` docs.
**09:50Z 20 Nov update.** All four chains are at review with verify passed (A6a and A6b with AT-8 waived), and they wake
at 10:40Z. Codex allows 2 jobs at once, so 2 reviews start and the other 2 retry every 30 min (up to 24 tries). Units
`at8v2-{a4,a5,a6a,a6b}` (`at8-advance-v2.sh`) apply the same AT-8 waiver to the post-fix verify (`verify2`). **The A3 gate
is RED (`check=2`, pilot not run), and the red is NOT AT-8:**
`tests/integration/pipeline/test_scheduler_driven_path.py::test_scheduler_and_workers_drive_release_with_only_the_two_gates`
(a job ended FAILED; 712/713; unit 3,260 and contract 478 green). Run alone it is intermittent: ec6b96c passed 2/2, A5
failed 1 of 2 runs, A6a and A6b passed. Card #450. Chain verifies never run `tests/integration/pipeline`. **A3 acceptance
waits on an operator call.**
**10:25Z 20 Nov update: ROOT CAUSE FOUND.** The operator chose one re-run of integration + pilot. In that re-run (unit
`a3-gate-rerun`) the pilot passed and integration went red on a different test (`test_t047_v2_composed_acceptance`, `ffmpeg
failed:` with empty stderr). `/var/log/aivora-critical-monitor.log` shows the CPU watchdog killed the test's ffmpeg at
02:37:04Z (first gate run), 09:45:04Z (the A5 single-test red) and 10:18:04Z (this re-run). It kills the top-CPU process
once the host stays at or above 500% CPU. So both A3 reds and card #450 come from the host, not the code. AT-8 is a
separate problem: the watchdog never killed a python process. Card #451 has the fix (cap gate and verify runs at one core,
or limit ffmpeg threads). Unit `a3-gate-rerun2` re-runs integration + pilot under `CPUQuota=100%`; if it is green → accept A3.
**10:50Z 20 Nov update.** `a3-gate-rerun2` (CPUQuota=100%) finished: pilot green, integration 702 passed + 11 setup ERRORs, all
from one fixture's `ffmpeg failed:`. The watchdog killed the capped ffmpeg at 10:35:04Z, so the cap does NOT help: the
watchdog kills the top single process. Card #451's CPUQuota fix is therefore wrong; the real fix is an operator-installed
watchdog exemption for test ffmpeg. Across the 3 integration runs at ec6b96c the reds are disjoint sets (1, 1 and 11 tests),
each matching a logged kill, and every test passed in at least 2 of the 3 runs. Unit 3,260, contract 478, pilot green ×2.
**A3 acceptance → operator** (recommendation: accept). **A3 ACCEPTED by the operator (20 Nov ~11:00Z) on this
evidence** at the A4 head `ec6b96c`; the `a3r6-*` docs are committed with this update. Card #451's CPUQuota fix is superseded
by the watchdog exemption (operator).
**12:05Z 20 Nov update.** Codex reviews: A4 NO-GO 4 BLOCKING, A5 10, A6a done, A6b 10. A6b's fix round is running; A4, A5 and
A6a are waiting for a z.ai L slot (2 L allowed, the other one is `ict-opus:d09-fixround1`). Watchdog exemption (operator
approved 20 Nov): the patched `aivora-critical-monitor.sh` is in the session scratchpad `keep/watchdog/`. If the top CPU hog
is an ffmpeg/ffprobe with `PYTEST_CURRENT_TEST` in its environment, it kills nothing that round (skipping to the next process
would have killed `ict_opus.watchdog` in the test). Dry-run tested: a test-owned ffmpeg is skipped, a non-test ffmpeg is
still killed. The operator installs it. The phase B Opus review is still refused by the pace rule (week 88%); on pace around
21 Nov 04:00Z.
**18:05Z 20 Nov update.** The watchdog exemption is INSTALLED (operator asked; backup `/usr/local/bin/aivora-critical-monitor.sh.bak-20261120`).
**A6b SHIPPED** at 15:38Z: all 10 BLOCKING fixed and confirmed by the Codex check. A4, A5 and A6a have waited ~6.5 h for a z.ai
L slot; both are held by `sfw-v4:sol` (Flash, SFW first) and `ict-opus:bridge-fix1`. The first `at8v2-*` watchers exited
early on status `waiting` (a bug in my script); fixed, and relaunched as `at8v2b-{a4,a5,a6a}`. The phase B review is now on
pace ~21 Nov 10:00Z (week 90%).
**18:10Z 20 Nov update.** Operator: A4 and A5 fix rounds run as size M (`a4.toml`/`a5.toml`). A4 runs under unit `a4-chain-m`
(the operator stopped `a4-verify-rerun`), and its fix `dramabox-a4:fix1` has been running since 18:03Z. A5 runs under `a5-chain-m`
(old runner stopped, exit 143) and waits for the next free slot as M. A6a stays L under `at8-advance-a6a`. The operator is away
until ~21 Nov 07:15Z. The Opus session waits on `wake-on-dramabox-event.sh` (a chain leaves running/waiting, the phase B review
changes, or the deadline).
**20:10Z 20 Nov update.** **A4 SHIPPED** at 20:03Z: head `a04b62c`, all 4 BLOCKING fixed, Codex check GO; verify2's only red
was AT-8 (waived). Cards: #466 (the A4 SHOULD-FIX, extension rewind KeyError) and #467 (the AT-8 root cause, from A6b's
review: no startup barrier at `test_runtime_lanes.py:138`; fixing it retires the waiver). **Integration is armed.** Unit
`v3-integrate-after-ship` waits for A5 and A6a to ship. It then creates worktree `.scratch/v3-integrate` (`feat/v3-integrate`
at `a04b62c`) and runs ai-chain `dramabox-v3-integrate` (`chains/v3-integrate.toml`): GLM merges A5 → A6a → A6b with `--no-ff`
(merges, not rebases, so the reviewed SHAs stay intact) per `v3-integrate-build-brief.md` (AT-1…AT-6, including
`tests/integration/pipeline`). The Codex review is scoped to the conflict resolutions (`git show --remerge-diff`, template
`chains/v3-integrate-review.md`). AT-8 waivers: units `at8-advance-v3i` and `at8v2c-v3i`.
**21:40Z 20 Nov update: A5 STOPPED, exit 3, one BLOCKING open → OPERATOR RULING (card #472).** Codex's check confirmed 9 of the
10 BLOCKING fixed (head `28facdf`). Still open: `review/v3_ui.py:239`, where ordinary FAILED jobs show "no UI action", with
no retry path. Not money, safety or data-loss, so the default is ship and card. SHOULD-FIX cards: #473 and #474. Integration
does not wait for the ruling. Unit `v3-integrate-after-ship2` (`v3-integrate-after-ship-v2.sh`) accepts A5 in exactly this
state (stopped, "open BLOCKING after check", head `28facdf`) and merges it as-is once A6a ships. The brief tells GLM not to
fix the open item. If the operator wants it fixed, that becomes one fix commit on `feat/a5-ui`, merged on top.
**23:45Z 20 Nov update.** A6a's fix round is done; verify2's only red was AT-8 (waived at 23:41Z), and its Codex check is
running. The integration launcher is now v3 (unit `v3-integrate-after-ship3`). v2 had exited during A6a's brief AT-8 stop;
v3 keeps waiting through stops a waiver resumes, and exits only on gave_up or after 30 h.
**23:50Z 20 Nov update: A6a STOPPED, exit 3, one BLOCKING open → OPERATOR RULING (card #475).** Head `dd5bd10`. Open:
`notifications/sender.py:157`, where a retry after AMBIGUOUS → 429 loses `possible_duplicate`. Not money, safety or data-loss;
the default is ship and card. SHOULD-FIX ×5 are on card #476. **INTEGRATION STARTED at 23:45Z** (unit
`v3-integrate-after-ship4`, launcher v4, which accepts A5 `28facdf` and A6a `dd5bd10` as ruling-pending). The worktree is
`.scratch/v3-integrate` (`feat/v3-integrate` at `a04b62c`), and ai-chain `dramabox-v3-integrate` is building. The brief lists both
open items as "Known open (operator ruling)", so GLM doesn't fix them. Unit `v3-integrate-after-ship3` (v3) is still waiting:
the auto-mode classifier blocked `systemctl stop`. It's harmless (it needs a6a=shipped, and the chain flock refuses a second
run); it exits on its own after 30 h.
**03:50Z 21 Nov update: V3 INTEGRATION SHIPPED (accepted by the Opus orchestrator on the evidence).** `feat/v3-integrate` is at
`d62705e` in `.scratch/v3-integrate`. Merges, in order: A5 `d9c129d`, A6a `ba8de79`, A6b `f278b70`, then one fix commit,
`d62705e`: two upgrade tests had asserted that their own migration was the only tail. Codex review (scoped to conflict
resolutions): GO, 0 findings, so no fix round. Verify: unit 3,345; v3 519 + contract 484 (no AT-8 red); pipeline 53, its first
full run. AT-1…AT-6 all PASS (`v3-integrate-REPORT.md`); NEEDS RULING: none. I re-checked by hand: merge order, ancestry of
all three branches, no duplicate migration numbers (A5 has none; 0040 is A6a's, 0050 A6b's).
**Operator, on return:** (1) rule on #472 (A5) and #475 (A6a); default ship and card. (2) Where `feat/v3-integrate` merges
to (not done; nothing is pushed). (3) Next Phase A: **A6c** has no design note yet, and **LOCK-ORDER v1.4** (merge E §10.1,
F §7.6, G's leaf rows, A4's and A6b's proposed rows; `LOCK-ORDER.md` is v1.3) is listed as Opus work. Opus is at 93% of its
week (reset 22 Nov 16:00Z), and the phase B review (unit `v3-opus-review-b3`, try 100+) gets back on pace only around
21 Nov 19:00Z. Recommendation: a GLM session (`cms glm`) drafts the A6c design note and the LOCK-ORDER v1.4 draft, Codex
critiques them, and Opus keeps its quota for B. Uncommitted in drama-box: this HANDOFF, `chains/{a4,a5}.toml` (size M),
`chains/a6b.toml` (marker fix), and the v3-integrate brief/toml/review template/report.
**09:30Z 21 Nov: GLM WEEKEND DRIVER RUNNING (operator: keep GLM busy until Opus resets, 22 Nov 15:59Z; Opus at 97%).** Unit
`glm-weekend-driver` (`glm-weekend-driver.sh`), log `journalctl -u glm-weekend-driver -o cat | grep '^\[wk\]'`. Tracks:
**T1** `dramabox-v3-cards` (`v3-cards-build-brief.md`): fixes cards C1–C11 (#472, #475, #466, #467/#423 AT-8 barrier with 20× AT-8
in verify, #473, #474, #476a–e) on `.scratch/v3-cards` (`feat/v3-cards` at `d62705e`). **T2** A6c: GLM drafts `a6c-build-brief.md`
and `chains/a6c.toml` (`a6c-brief-draft-brief.md`), then ai-chain `dramabox-a6c` on `.scratch/a6c-prod` (`feat/a6c-prod`), with the
design note written alongside the diff and migrations 0060–0069. **T3** LOCK-ORDER v1.4: GLM draft `LOCK-ORDER-v1.4-draft.md` →
Codex critique → GLM apply plus a rulings file. `LOCK-ORDER.md` stays untouched until accept. **T4** `dramabox-v3-integrate2`: once T1
and T2 end OK (shipped, or one BLOCKING open after the check), it merges cards then A6c onto `d62705e` (`v3-integrate2-build-brief.md`).
AT-8 waiver units: `at8-wk-*` and `at8v2-wk-*`. **For Opus after the reset:** accept LOCK-ORDER v1.4, rule on any NEEDS RULING items,
and run the phase B review (still pace-blocked).
**09:10Z 22 Nov update.** The weekend driver finished at 21:11Z 21 Nov. **v3-cards SHIPPED** (`825ba4d`, check GO). **v3-integrate2
SHIPPED** (`9757d42`, review GO, unit 3,352; cards + A6c merged): **Phase A is complete and integrated.** **A6c STOPPED** with 1
BLOCKING open (`pipeline/production.py:588`: qualification refusals use up notification retries, so the operator's alert is
dead-lettered after about 7 min). The operator chose a Flash fix: unit `a6c-flash-fix` (`a6c-flash-fix.sh`, brief
`a6c-fix-flash-brief.md`) runs build-flash → `build` if not green → merges `feat/a6c-prod` into `feat/v3-integrate2` → v3+contract
there (log `a6c-fix-int2-tests.log`). LOCK-ORDER v1.4: draft + Codex NO-GO (2 BLOCKING) → 4/4 accepted and applied; waiting for the
Opus/operator accept. **The phase B review unit gave up at 13:57Z 21 Nov (60 h window); relaunch it after the Opus reset, 22 Nov 16:00Z.** Reviews: at 10:40Z only `dramabox-a6b:review` got a Codex slot; a4, a5
and a6a got exit 75 and retry every 30 min (next try ~11:10Z).
3. **C v0.5** (done, see above): (unit `c-spec-v05`, GLM, `phase-c-v05-brief.md`). The operator ruled on C's
   CUT/OPERATOR items on 19 Nov (DECISIONS "Phase C": OC-O1 B, OC-C2 A, OC-C4 A, OC-C1/OC-C3 kept).
   On `PHASE C v0.5: DONE`, read `phase-c-v05-REPORT.md` and commit the spec.
   `a5-pipeline` was fixed on 19 Nov at 03:05Z: it now starts A5 as soon as the A4 verify fix lands,
   not after A4's full verify.
4. B review lands: run the 18 Nov list, item 2 (CUT/OPERATOR items, `DECISIONS.md`, the v0.5
   briefs).
5. LOCK-ORDER v1.4, then A6a → A6b → A6c, as in the 18 Nov list.

### Previous resume: 18 Nov 18:20Z (Opus session 7cfbea7c ends; the next session drives with ai-chain)

**Running as systemd units.** They survive the session. Scripts are in
`/tmp/claude-0/-root-AIVORA/7cfbea7c-a093-43f5-8f49-a3e822a6adb3/scratchpad/keep/`, with a durable
copy in `.scratch/orchestrator-scripts/`.

| Unit | What it does | Ends with |
|---|---|---|
| `a3r6-ruling-a4` | 1. The A3R-6 ruled fix (Flash, `a3r6-ruling-brief.md`; Ruling A: gate the NOT_FOUND rearm, withdraw the PENDING_SUBMIT test).<br>2. Launches `a3-gate2` (the full gate at the A3 ship head).<br>3. Runs **ai-chain `dramabox-a4`** in the foreground (`v3-workflow/chains/a4.toml`, priority file `{"first":["sfw","drama-box"]}` per the operator's Drama Box override). | Log lines `[a3r6]` / `[a4-chain] ai-chain exit=N`. 0 = SHIP, 3 = STOP FOR OPERATOR, 4 = verify failed. |
| `a3-gate2` (starts later) | `make check` + `make pilot` at the A3 ship head in `.scratch/a2-gate` | Receipts in `.scratch/a2-gate/.scratch/gate/` (`overall.exit`, `a3-keyids.log`; previous runs kept as `prev-<sha>-*`) |
| `v3-spec-opus-review-bc2` | Opus reviews of B (normal pace rule), then C (operator-approved pace override, C only; models.json goes 8 → 0 → 8 with a trap restore) | `opus-review-phase-{B,C}.md`, marker `OPUS REVIEW <P>: DONE` |

Check progress with these commands (no model calls):

```bash
python3 ~/.claude/scripts/ai_chain.py status dramabox-a4
journalctl -u a3r6-ruling-a4 -o cat --no-pager | grep -E '^\['
journalctl -u v3-spec-opus-review-bc2 -o cat --no-pager | grep -E '^\[opus-review\]' | tail -3
cat /root/AIVORA/drama-box/.scratch/a2-gate/.scratch/gate/overall.exit
```

**A3 state.**
- Build `86f6e2e`, gate green at it: 3,260 unit, 477 contract, 671 integration, pilot OK.
- Codex review: FIX-REQUIRED, 6 BLOCKING.
- Fix round 1 `dde40b2`: Codex check closed A3R-1..A3R-5; A3R-6 regressed.
- The Small follow-up stopped for a ruling. Opus ruled A (report §3: PENDING_SUBMIT can never
  reach dispatch), and the ruled fix is now running.
- When `[a3r6] A3 ship head <sha>` appears:
  - read `a3r6-fix-REPORT.md`;
  - read `a3-gate2`'s `overall.exit`;
  - commit the A3 docs (`a3r6-*`) in the main checkout.

  **A3 is then shipped.** No further Codex round: the A3R-6 follow-up is test-gated.

**A4 via ai-chain.**
- The build brief is `a4-build-brief.md`. GLM writes `A4-design-note.md` and `a4-build-REPORT.md`
  in the main checkout and does not commit them. Migrations start at 0036.
- Verify: the done marker, `make lint`, `tests/integration/v3` + `tests/contract`.
- Scope: `^microdrama/.*`.
- **The review is held until 20 Nov 10:40Z** (`review_not_before`), because Codex's week was at 99%
  and resets 20 Nov 10:31Z.
- Results land in `v3-workflow/chains/a4/` (`REPORT.md`, with card candidates). On exit 3, bring
  the open BLOCKING findings to the operator. Safety path, so not ship-and-card.
- After SHIP, commit the A4 note and report, then run the gate (`a3-gate-sha.sh <sha>` in
  `.scratch/a2-gate`).

**Next session, in order:**
1. **A3 accept** (above).
2. **B/C Opus reviews land** (B needs Opus back on pace: about 19 Nov 07:00Z if no Opus is used
   before then). Then:
   - bring their CUT/OPERATOR items to the operator;
   - record the rulings in `DECISIONS.md`;
   - render `phase-{b,c}-v05-brief.md` from `opus-review-apply-brief.md`, bumping from B v0.6 and
     C v0.4.1, and folding in OF-3's ≥9000/carrier exclusion and C3's GD5;
   - run the GLM doc jobs (like `spec-fixes-eg-after-f.sh`) and commit on accept.
3. **LOCK-ORDER v1.4** (Opus): merge E §10.1, F §7.6, G's leaf rows and A4's proposed rows.
4. **While A4 waits for Codex** (from about 19 Nov 01:00Z to 20 Nov 10:40Z), consider writing the
   A5 brief and chain TOML. A5 is the UI shell, with its note written with the diff. It could build
   on top of A4 without waiting for A4's review. That pipelining is a judgment call: the spec says
   one package at a time, but it wastes about 30 h of idle GLM time.
5. **Then A5 → A6a → A6b → A6c**, one chain TOML each.
   - A6b's note is already critiqued (`A6b-design-note.md`).
   - The A6a brief must register G's `track.wait_started` scope variant and
     `ops.llm_route_paused`/`resumed`.
6. **Cards:** #409–#427 are filed. A4's card candidates come from `chains/a4/REPORT.md`.

**Housekeeping done this session:**
- The A3 probe stub was deleted.
- `microdrama/.venv` was added to `.git/info/exclude`, so the worktree is clean for ai-chain
  preflight.

### Update, 16 Nov 17:15Z (Opus session 7cfbea7c): v3 resumed, two parked items routed

- **Routing rulings (Opus):**
  - No Goldfish for any remaining item except the future D spec. B/C/E/F/G specs already went through
    Goldfish and critiques.
  - Packages whose spec or note is already accepted go straight to GLM build → one Codex review.
    They get no further critique rounds.
  - No more wording rounds on the A2 note.
- **A0-R1 = ai-route's `dramabox_llm` role** (claude-configs worktree `/root/.claude/.claude/worktrees/a0r1-airoute`).
  It is not DB code and is independent of A2's locks.
  - Fix round 2 is building: tag `dramabox:a0r1-fix2`, brief `v3-workflow/a0r1-fix2-brief.md`
    (RR2-1..7, all accepted), report `a0r1-build-REPORT.md`.
  - Next: a narrow Codex round 3 on RR2-1..7 only, **operator-approved 16 Nov**. Brief
    `v3-workflow/codex-a0r1-rereview-r3-brief.md`, scope `b9137f8..HEAD`.
  - **Fix2 DONE** at `f24de0a`: 15 red → green, full suite 122 passed, snapshot baselines unchanged.
  - **Codex R3 = FIX-REQUIRED** (`codex-review-a0r1-r3.md`): RR2-4/5/7 CLOSED; RR3-1..4 BLOCKING (RR3-4
    is new in fix2); RR3-5 SHOULD-FIX.
  - **Opus ruling:** no Codex round 4. One *structural* fix round, `v3-workflow/a0r1-fix3-brief.md`:
    - S1: one output guard at startup;
    - S2: one `finalize()` funnel with fixed precedence and a deadline check at selection;
    - S3: positive isolation evidence counts without an init event;
    - S4: the replay barrier is durable before emission, and a claim is never released without a
      completion record.

    Fix2 ruling 3 stands; report judgement call 4 is overruled.
  - **Fix3 DONE `1ce19ad`, verified by Opus 19:45Z:**
    - the 10 Codex-reproduction tests in `test_dramabox_fix3.py` passed on Opus's re-run
      (`10 passed in 45.25s`);
    - the report gives the full suite as `132 passed`;
    - `strict_finalize` is the single funnel; Opus read it and the exit-path map.
  - **One Opus finding, F4.** A stuck claim (barrier unwritten) becomes reclaimable after 10 minutes,
    which is exactly its `retry_at_ms`. The A0-D reconciler retries at `retry_at_ms`
    (`reconciler.py:274`), so a barrier failure re-runs the paid attempt. Fixed as Small **fix4**
    (`v3-workflow/a0r1-fix4-brief.md`, tag `dramabox:a0r1-fix4`, marker `A0-R1 FIX4: ALL DONE`):
    - the stuck marker carries the full result, and the next claimant repairs the barrier and replays
      it;
    - the owner retries the barrier before it exits;
    - the 10-minute window is deleted.
  - **Fix4 DONE `61c2b2e`. A0-R1 ACCEPTED (Opus, 16 Nov ~20:20Z).**
    - Opus re-ran fix4's 3 tests plus the RR3-4 test: `4 passed in 29.13s`. The report gives the
      full suite as `135 passed`. Opus read the diff.
    - Judgement call accepted: the owner retries the barrier 3 times *before* its single emission,
      not after, so the emitted terminal shows the true barrier state.
    - Residual, accepted: if the annotation write itself fails (disk full), the dead marker stays
      reclaimable. This is the same class as a mid-run kill, which is out of scope per spec.
  - **MERGED into live `/root/.claude` main as `5bb89b2` (operator, 18 Nov ~00:35Z; not pushed).**
    - The merge was clean apart from one file. The live tree's uncommitted `models.json` change (the
      `build-luna` role) was set aside as a patch, re-applied after the merge, and left
      uncommitted as before. The patch is `scratchpad/keep/models-live-uncommitted.patch`.
    - `ai-route --list` works.
    - A0-R1 suite on live main: **134 passed, 1 failed.** The failure,
      `test_regression_r1d.py::test_pure_helpers_and_list_unchanged`, comes from the uncommitted
      `build-luna` role: it adds a line to `--list` that the pristine-main snapshot lacks.
      - If the operator commits `build-luna`, refresh that snapshot fixture in the same commit.
    - The older script tests pass when run directly: `test_guards`, `test_goldfish`, and
      `test_observability` (ALL PASS on a re-run). They are not pytest-collectable.
- **Worktrees cleaned 16 Nov (operator OK):** 21 removed with `git worktree remove` (about 1.1 GB freed).
  Kept: `a0d-gateway`, `t031-fix3-worktree`, `t031-native-worktree`. Gate receipts, HEADs and the
  deliberate uncommitted diffs (`t031-r4v-prod7060`, `/tmp/t031-luna-redcheck`) are archived in
  `drama-box/.scratch/gate-receipts/`. Receipt paths quoted in older entries below now live there,
  under the worktree's name.
- **A2 lock order:**
  - Fact map done: `v3-workflow/lock-factmap.md` (39 locks, 29 paths, 8 conflicts).
  - **`v3-workflow/LOCK-ORDER.md` v1.0 written (Opus).** It is the single ranked lock order for
    phases A–G and replaces A2 §8.1. It has rules LO-1..8, guards, leaf families, waivers W1–W4, the
    N2R4-1/2/3 rulings (Codex's replacements adopted), and a test-only lock-order tracer as the first
    step of the A2 build.
  - Codex critique done (`codex-lock-order-critique.md`): FIX-REQUIRED, LO-C1..C6, **all accepted**.
    **LOCK-ORDER v1.1 committed `9a381bf`** (rulings in its §9).
    - **Correction:** the 16 Nov "no path locks both `provider_operations` and `pod_leases`" claim was
      wrong (a single-line grep missed multi-line SQL). The T031 benchmark does lease → reservation →
      operation; W2 is now unproven until the tracer bootstrap.
    - **New: package V1-LOCKFIX (Small)** for known V1 deadlocks K1 (identity lock vs story claim) and
      K2 (publishing post → episode). It runs after the A2 build so the tracer checks it.
  - **A2 note v1.5 ACCEPTED** (`ed10ee7`, GLM fold; Opus checked the diff). R4 is closed and §8 cites
    LOCK-ORDER by rank.
  - **A2 BUILD RUNNING** (started 16 Nov ~18:00Z):
    - systemd unit **`a2-build-loop`** (script
      `/tmp/claude-0/-root-AIVORA/7cfbea7c-a093-43f5-8f49-a3e822a6adb3/scratchpad/keep/a2-build-loop.sh`),
      tag `dramabox:a2-build`, brief `v3-workflow/a2-build-brief.md`;
    - worktree `.scratch/a0d-gateway`, branch `feat/a0d-gateway` from `307a81e`;
    - packages P0 (tracer + bootstrap + W2 table) → P1–P3 (0032–0034) → P4 (lookup/admission + §8.2
      fixes + LO-C2) → P5 (STORY LOCK attach, AR-6) → P6 (Costs API);
    - report `a2-build-REPORT.md`, marker `A2: ALL PACKAGES DONE`. The loop resumes across z.ai
      windows (at most 6 runs, 36 quota retries). Check it with `journalctl -u a2-build-loop -o cat`.
    - **19:45Z:** run 1 hit the z.ai 429 at 19:10Z and then hung instead of exiting. Opus stopped the
      `claude` child; ai-route returned 75 and the loop resumes after its 600 s sleep. Run 1 left
      about 1.7k lines uncommitted (0032–0034, tracer, budget/core edits) and no report. The brief now
      has a resume rule: keep that work, write the report first, commit package by package.
    - **17 Nov 09:30Z:** P0 `b0efa86`, P1 `ef438a3`, P2 `0a00cfb`, P3 `83d422b`+`30e2b40`,
      P4 `641ed7f` and P5 `bba09ca` are committed. P6 (forecasts, Costs API) is mid-work: the
      unverified tree is snapshotted at `wip/a2-p6-session3`. The loop used up its 36 quota retries
      and exited 75. Opus restarted the unit with fresh counters; it resumes at the z.ai reset.
    - **A2 BUILD DONE 17 Nov 11:09Z, HEAD `825bf0f`** (P6 `825bf0f`; report marker
      `A2: ALL PACKAGES DONE`, deviations D-1..D-8). Opus's rulings:
      - **LOCK-ORDER v1.2 §10**: NEW-1 → known defect K1b; NEW-2 → K3; W2 accepted as a waiver
        (40P01 rollback, benchmark-owned rows, attended T031); tracer re-entrancy (D-2) and the
        bootstrap coverage gap accepted.
      - D-7: the forecast checkpoints ship as the callable `forecast_gate_blockers`. **A3 must inject
        it at render admission, and A6 must wire it into the CAST_LOCK handler.** Carry this into
        both builds.
    - **Running:**
      - full gate, unit **`a2-gate`**, in the pinned checkout `.scratch/a2-gate` @ `825bf0f`;
        receipts in `.scratch/a2-gate/.scratch/gate/`;
      - Codex review, tag `dramabox:a2-review` (brief `codex-a2-review-brief.md`, out
        `codex-review-a2.md`). Its checks include that C1–C3 are no longer classified in the tracer
        registry.
    - **Next:** the A2 fix round, if Codex asks for one, then **V1-LOCKFIX** (brief written:
      `v1-lockfix-brief.md`, covering K1, K1b, K2, K3).
    - **Codex A2 review (11:24Z): FIX-REQUIRED**, `codex-review-a2.md`. 4 BLOCKING:
      - A2R-1: stale invoice-verification snapshot;
      - A2R-2: V3 posting paths missing step attribution;
      - A2R-3: V1 replay hash changed by `step_key: null`;
      - A2R-4: provider totals misclassify adjustments.

      Also 11 SHOULD-FIX (tracer gaps, registry too broad, weak race and A-T9 oracles, 7b order) and
      one minor. Opus accepted all. LOCK-ORDER **v1.3** makes the code's steps → envelope order
      normative, with `ORDER BY` required (A2R-6). It also corrects B-4 to same-identity
      re-entrancy only (A2R-13); Opus's v1.2 ruling was factually wrong.
    - **Fix round 1 closed at `2d7ee72` (17 Nov ~13:30Z), under the operator's round budget of
      17 Nov.**
      - Done: A2R-1..A2R-14 plus the 0034 minor, in commits `dc87070`..`2d7ee72`. GLM's run hit
        the z.ai 5h limit at 13:13Z.
      - A2R-15 (missing A-T9 negatives and 3 weak oracles) is a test-oracle finding, so under the
        budget it becomes a **Mission Control card, not a round**.
      - GLM's partial A2R-15 edit (`tests/integration/v3/test_budget_hierarchy.py`) is still
        uncommitted in the a0d-gateway worktree.
      - Unit `a2-fix-chain` must be stopped (`systemctl stop a2-fix-chain`). Otherwise it resumes
        A2R-15 at the 15:27Z z.ai reset. Auto mode refused the stop, so it is the operator's.
    - **Gate baseline on `825bf0f`:** 589 passed, 1 failed, pilot not run.
      - The failure: `test_repair_media_chain.py::test_caption_defect_rebuilds_outputs_then_resolves_and_reopens`
        hit the 300 s pytest timeout. It is a media rebuild under load, the same class as the
        parked ffmpeg flake, and not budget code.
    - **Running:**
      - Opus's re-run of the fix node ids at `2d7ee72` (pinned checkout `.scratch/a2-gate`,
        log `scratchpad/keep/a2-fix1-rerun.log`).
      - The Codex check, effort high, of A2R-1..A2R-4 only. Brief:
        `v3-workflow/codex-a2-fix1-check-brief.md`; output: `codex-check-a2-fix1.md`.
    - **Codex check (effort high), verdict OPEN** (`codex-check-a2-fix1.md`):
      - A2R-2, A2R-3 and A2R-4 are closed.
      - Still open, A2R-1 residual: ingestion never takes verification's per-Pod guard (451050),
        so a new bucket can still cause a false `MISMATCHED`.
      - New BLOCKING, A2FIX1-M1: unreserved `CREDIT` rows count as provider settled spend
        (`reports.py:385`).
      - Both are on the money path, so under the round budget they go to the operator.
        Opus's recommendation is the Small draft `v3-workflow/a2-fix1b-addendum.md`, run as Part 0
        of V1-LOCKFIX with no further Codex round.
    - **Update, 22:55Z:** the stop never happened, so `a2-fix-chain` ran to completion at 19:09Z.
      - **A2 fix1 ALL DONE at `868840c`:**
        - A2R-15 done (`657fa03`).
        - Two residuals fixed: `bc1d1c9`, a foreign research target locked before refusal;
          `868840c`, a regression the A2R-2 fix introduced in the HC2 incident path, which billed
          one window twice. The existing HC2 test is the oracle.
      - **V1-LOCKFIX ALL DONE at `3b5cb33`:** K1 `0e234f3`, K1b `6f2e24e`, K2 `f067d41`,
        K3 `5473171`. Registry entries K1, K1b, K2 and K3 removed.
      - The operator approved the Codex check's two leftovers as **a Small fix with no Codex**:
        `v3-workflow/a2-fix1b-brief.md`. It also cuts the slow caption test, which took 277 s
        against its 300 s timeout even on the pre-A2 base.
      - **Fix1b ALL DONE at `7d580fc` (01:29Z)**, report `a2-fix1b-REPORT.md`:
        - Ingestion now takes the per-Pod guard 451050 in its single sorted plan. Red: the false
          `MISMATCHED`.
        - `CREDIT` is excluded from provider settled spend. Red: `(0, 100000)`.
        - Caption test: 301.7 s → 81.4 s with the timeout untouched. The cause was the ffmpeg
          derivative wave, and the repair tests now skip it through a mock-runner flag.
        - Card candidates GLM noted:
          - an OPEN/skip bucket insert is still outside verification's window;
          - `test_reserve_races_amendment_raise_between_two_reserves` flakes under CPU
            contention.
      - **A2 FINAL GATE PASSED at `7d580fc` (18 Nov ~03:00Z).** Receipts are in
        `.scratch/a2-gate/.scratch/gate/` (the baseline is `check-825bf0f.log`).
        - fix1b's node ids: 3 passed (caption 75 s).
        - `make check` passed: unit 3260, contract 473, integration 607, and the line "make check:
          all offline checks passed".
        - `make pilot` passed (mock, settled 303000 µUSD, fake providers).
        - **A2 is complete.**
  - **A3 build STARTED (18 Nov ~03:40Z):**
    - Brief `v3-workflow/a3-build-brief.md`: note v1.3 (Codex R5 APPROVE), base `7d580fc`, packages
      P0–P6, and D-7's render-admission forecast gate in P6.
    - Unit `a3-build`, script `scratchpad/keep/a3-build-loop.sh`, effort xhigh. It resumes across
      z.ai windows and stops after 10 runs.
    - The unit runs with `MemoryMax=4G` only, because host memory was tight (2 GB free with the ICT
      shadow run). The first two launches also set `OOMScoreAdjust=500`. That made every headless
      claude exit within seconds with no transcript (memory note
      `oomscoreadjust-breaks-headless-claude`). Relaunched without it at ~04:00Z; running.
    - Report `a3-build-REPORT.md`, marker `A3: ALL PACKAGES DONE`.
    - After it, per the round budget: one Codex review (xhigh), one GLM fix round (BLOCKING
      production findings only), one Codex check (effort high), then the gate.
    - **DONE 15:00Z at `86f6e2e`** (P0 `65b4120` … P6 `86f6e2e`; report `a3-build-REPORT.md`).
      - GLM's own runs: v3 integration 293 passed, lanes 11/11, A-T18 6/6, lock-order 30/30,
        fence 38/38, contract 477, lint clean.
      - One design-level deviation is flagged for the review: `WorkerDeployment.v3_job_types`
        (default off).
      - The untracked stub `microdrama/tests/integration/v3/test_zz_probe.py` in the build tree is
        safe to delete.
    - **Round 1 STARTED 15:02Z, two units in parallel:**
      - `a3-review`: Codex xhigh, brief `codex-review-a3-brief.md`, output `codex-review-a3.md`.
        Codex's week was at 91% (resets 20 Nov 10:31Z).
      - `a3-gate`: script `scratchpad/keep/a3-gate.sh`; the pinned checkout `.scratch/a2-gate` is
        moved to `86f6e2e`. It runs the key node ids, then `make check` + `make pilot`. Receipts are
        in `.scratch/a2-gate/.scratch/gate/` (the A2 receipts are kept as `a2-7d580fc-*`).
      - Host load was about 32 on 8 cores (the ICT session plus MT5). If a race test fails, re-run
        that test alone before treating the failure as real.
    - **Queued, so the round budget runs without the orchestrator:**
      - Unit `a3-fix-chain` (`scratchpad/keep/a3-fix-chain.sh`) waits for both units. Then:
        - one GLM fix round (`a3-fix1-brief.md`): BLOCKING findings in production code plus real
          gate failures only. A conflict with the note or LOCK-ORDER, or a redesign, goes to
          pending-ruling;
        - one Codex check, effort high (`codex-a3-fix1-check-brief.md` → `codex-check-a3-fix1.md`).
      - Unit `a4-after-a3` (`scratchpad/keep/a4-after-a3.sh`) starts the **A4 build**
        (`a4-build-brief.md`; note written with the diff, migrations from 0036) only when A3 ships
        clean: either nothing to fix, or the check says SHIP with no pending-ruling. Otherwise it
        exits for the orchestrator.
      - After A3 ships, the orchestrator re-runs the gate at the ship head.
  - **Opus spec reviews STARTED (18 Nov ~06:00Z, operator request):**
    - C, E, F and G were drafted, revised and ruled by GLM over the weekend; B's v0.4–v0.6 were
      GLM's too. All were written before the final A1–A3 notes and LOCK-ORDER v1.3.
    - Brief `v3-workflow/opus-spec-review-brief.md` (one template). Each review runs as a separate
      headless `ai-route plan` job (Opus, effort high, $8 cap), one at a time, in the order
      F, B, C, E, G.
    - Unit `v3-spec-opus-review`, script `scratchpad/keep/opus-spec-review-chain.sh`. It retries
      every 20 minutes if Opus is off pace or its 5h window is spent.
    - Outputs: `opus-review-phase-<P>.md`, marker `OPUS REVIEW <P>: DONE`. Findings are BLOCKING,
      SHOULD, CUT (scope cuts for the operator) or OPERATOR, each with exact fix text.
    - **F:** v0.4 already applied the round-2 rulings, so this review is F's round-3 check and
      replaces the Codex r3.
    - **Queued:** F v0.5 (GLM applies the BLOCKING and SHOULD findings; brief
      `phase-f-v05-brief.md`). Unit `f-spec-v05-after-a3` starts it once A3 is done and the F
      review is in. It does not commit; the orchestrator commits on accept.
    - Fix jobs for B, C, E and G get queued once their findings land, before each phase builds.
    - **Results (08:14Z):**

      | Spec | Verdict | BLOCKING | SHOULD | CUT | OPERATOR |
      |------|---------|---------:|-------:|----:|---------:|
      | F | SOUND WITH FIXES (also the round-3 check) | 5 | 8 | 3 | 1 |
      | E | SOUND WITH FIXES | 4 | 5 | 2 | 2 |
      | G | SOUND WITH FIXES | 6 | 6 | 3 | 2 |

    - **Systemic gap:** none of F, E or G places its transactions in LOCK-ORDER v1.3 (OF-2, OE-1,
      OG-7). That is the failure mode that cost A2 four rounds. Expect the same gap in B and C.
    - **B and C did not finish:** Opus's 5h window ran out mid-job (exit 1, no transcript). Opus is
      barely on pace (64% of the week used, 8.3%/day left against 8 needed), so B and C rerun after
      the weekly reset: timer `v3-spec-opus-review-bc` fires at 22 Nov 16:30Z and reruns the chain,
      which skips the specs already done. B builds only after A6c, so this costs no critical-path
      time.
    - **Superseded at 12:24Z (operator):** "Proceed with B and C now", then "Let it run past the
      pace limit for C".
      - Unit `v3-spec-opus-review-bc2`, script `scratchpad/keep/opus-review-bc-override.sh`.
      - B runs under the normal pace rule and retries every 20 minutes (68% used, 7.7%/day left
        against 8 needed).
      - C then runs with the override: models.json `opus_min_pct_per_day_left` drops 8 → 0 only
        until C's job is admitted, then goes back to 8 (with a trap restore on exit). The override
        covers C only.
      - The 22 Nov timer stays armed as a fallback.
    - **Operator, 18 Nov:** took every recommended CUT and OPERATOR option. They are recorded in
      `DECISIONS.md` ("Opus spec reviews: scope cuts and decisions"), together with the cross-phase
      follow-ups for B, C and D.
    - **Queued fix jobs (GLM, docs only, no commits):**
      - One template, `opus-review-apply-brief.md`, rendered as `phase-{f,e,g}-v05-brief.md`.
      - F runs first (unit `f-spec-v05-after-a3`), then E and G (unit `spec-fixes-eg-after-f`).
      - Neither starts until A3 is done.
      - Each writes `phase-<p>-v05-REPORT.md`, marker `PHASE <P> v0.5: DONE`.
      - The orchestrator commits on accept.
      - **Accepted and committed:** F v0.5 `e5052f1` (17/17 findings); E and G v0.5 `0642b32`
        (13/13 and 17/17). SPEC-v3 changed only where DECISIONS named an edit: §15 deferrals, the
        §4.7 date-free end card, and the §16.3 throughput row.
      - **Cross-phase requests carried forward:**
        - The orchestrator merges E §10.1, F §7.6 and G's leaf rows into **LOCK-ORDER v1.4** before
          each phase's first note is accepted.
        - The A6a brief registers G's `track.wait_started` scope variant and
          `ops.llm_route_paused`/`resumed` (OG-5/OG-6).
        - The D spec pins ED5 and ED7.
        - The B/C fix briefs take the OF-3 carrier exclusions and C3's GD5.
    - **Cards filed 18 Nov (Mission Control #409–#427):**
      - #409–#411: spec deferrals (OE-11, OG-15, OE-13).
      - #412–#420: A3R-7..A3R-15.
      - #421–#423: the A3 fix check's test cards and the AT-8 flake.
      - #424–#426: the A2 carry-overs.
      - #427: the stray `docs/microdrama-system/v3/workflow/` files.
    - **Next:**
      1. **Done 23:00Z: Opus verified V1-LOCKFIX and the residuals at `3b5cb33`: 61 passed.**
         - The set: the K1/K1b/K2/K3 races, the tracer units, `test_lock_order.py`, A2R-15's six
           tests, and the `bc1d1c9` and HC2 (`868840c`) oracles.
         - Caption test: 276.8 s at `3b5cb33`, the same as pre-A2, so its slowness is not from A2.
         - Opus verifies fix1b when it lands.
      2. A fresh full gate on the final HEAD.
  - **After the A2 build:**
    1. Opus rules on the `pending-ruling` items and the W2 table, and re-runs the red/green lines.
    2. Codex review of the build.
    3. Full gate.
    4. V1-LOCKFIX (K1 / K2).
- **Parked:** the ffmpeg flake under concurrent load (`edit.assemble_episode` / `edit.variants_and_hooks`).
  It is a Small fix and will ride with a later build.

### Update, 16 Nov 06:5xZ (Opus session f858662b): T031 R5 ACCEPTED, weekend handoff received

- **T031 R5 ACCEPTED at `45811d3`** (`feat/t031-r5`, worktree `.scratch/t031-r5`, NOT merged/pushed).
  r5-fix1 (`6bcdbfa..c02e918`, killed by the 16 Nov 00:14Z disk-full but all commits intact) → Codex R2
  FIX-REQUIRED (7/10 fixed + R5W-1/2) → r5-fix2 (`c02e918..45811d3`) → Codex R3 (operator-approved
  narrow round) **ACCEPT**. `make check` green at `c02e918` and at `45811d3`. RR-T3 PASSED: local
  rebuild `a9c2092d…`, CPU smoke hash `1a6023e2…` byte-identical, real in-image discovery recorded in
  `BUILD_EVIDENCE.md`. Trail: `T031-fix-round/r5-review-rulings.md`.
- **Done 16 Nov (operator-requested):** `feat/t031-r5` merged (`34185eb`) + pushed; image re-pushed to GHCR,
  **pinned `ghcr.io/clarenze-c/drama-pika-h3-flex@sha256:4438f721…235ef4`** (CPU hash `1a6023e2…` holds); pinned
  capture `node_schema_sha256 3fbd5a9a…` in `t031-benchmark/schema-capture-20261116/` (see `BUILD_EVIDENCE.md`).
- **Operator next (T031):** token file, A40 quote, authorization, live run.
- Weekend summary + parked items (A2 lock order, A0-R1 fix, F/D specs): `v3-workflow/WEEKEND-HANDOFF.md`.

### Update, 13 Nov 03:30Z (Opus session e4e3c05c): weekend handover to a GLM orchestrator

- **Weekend front door: [v3-workflow/WEEKEND-GLM-RUNBOOK.md](v3-workflow/WEEKEND-GLM-RUNBOOK.md)**: hard rules, the Q1–Q7 queue,
  STATE (GLM appends), OPERATOR QUEUE. Opus re-checks GLM rulings on Mon 16 Nov.
- A0-D built (D3 `c25b527`, done marker); full gate running (unit `a0d-offline-gates`, `.scratch/a0d-gate`).
- Master `SPEC-v3.md` v0.4.6 is self-contained: the v0.1 §4.1/§4.2 clauses and V3-AT-1..32 are folded in, and the
  `SPEC-v3-v0.1.md`/`-v0.3.md` snapshots are removed (in git at `5d79ae8`).

### Update, 12 Nov 14:50Z (Opus session e4e3c05c): T031 paid-run inputs done; run-readiness (R5) spec

- **Operator inputs, all recorded in DECISIONS:**
  - rights for the private benchmark confirmed;
  - Thai listener available;
  - references picked A2/B2, generated with Nano Banana `gemini-nano-banana-2.1` on ARISA's Vertex project;
    manifests in `t031-benchmark/references-r{1,2}-manifest.jsonl`;
  - voices A = tee, B = meow, neutral Studio V4 clips (`voices-manifest.json`).
- **Voices, decided:** one neutral reference per speaker, emotion via prompt (master SPEC v0.4.5, phase B v0.3).
- **Image:** `build.sh` fixed (`304ea77`). The image was rebuilt, and its CPU schema is byte-identical to the attestation.
  The operator pushed it and made it public: `ghcr.io/clarenze-c/drama-pika-h3-flex@sha256:e4ccc004…`.
  R5a needs a rebuild and re-push.
- **Paid run NOT signable yet:** the [fact map](t031-benchmark/paid-run-factmap.md) found no weight provisioning, no ready
  gate, no live-schema path, no run-assembly tool and no timings.
  - Operator approved building [run-readiness](T031-run-readiness-spec.md) v0.1; any capture cost counts inside the $8.
  - Goldfish is scheduled for 13 Nov 03:40Z (unit `t031-r5-goldfish`). Then the orchestrator resolves its findings,
    then the Codex critique after the 10:30Z reset, then the GLM build.
- **GLM queue:** the operator's SFW job takes the 17:37Z window alone. A0-D (D1 `365bff9`, D2 `2352e73` done; D3 left)
  was moved to timer `a0d-build-loop-r2` at 22:40Z.

### Update, 12 Nov 05:40Z (Opus session e4e3c05c): T031 ACCEPTED; A0-D queued

- **T031 H-2 ACCEPTED at `0cda424`** (R4: R1 `92f7b51`, R2 `621e49e`, R3 `0cda424`). Record:
  [h2-r4-orchestrator-verify.md](T031-fix-round/h2-r4-orchestrator-verify.md).
  - The orchestrator re-ran all 4 red claims in fresh worktrees; each reproduced with the same count and
    defect.
  - R1 was read against R7 and R3 was read for the money path.
  - Full gate at `0cda424`: GREEN (3,068 unit / 462 contract / 275 integration passed; pilot OK).
  - `feat/t031-pika-flex-native` was fast-forwarded to `0cda424` (local, not pushed).
  - Known limits for phase D: HC-6, HC-9, HC-11, HB-13 (broad), and the R1 residual: a bound probe whose
    read fails for another reason still reaches force plus attestation.
  - A paid T031 run is still operator-gated: the $8 sign-off, image, weights, references and voices.
- **A0-D queued:** unit `a0d-build-loop` (script `scratchpad/keep/a0d-build-loop.sh`, tag
  `dramabox:a0d-build`).
  - Worktree `.scratch/a0d-gateway`, branch `feat/a0d-gateway` from `0cda424`, migration 0027.
  - The brief's base section is now filled in, with the `/usr/sbin` PATH note and a resume clause added.
  - It waits for z.ai 5h < 50% (reset 07:35Z) and resumes across windows until
    `A0-D: ALL PACKAGES DONE`, for at most 4 runs.
  - The orchestrator then runs the gate. The Codex review (A0S-1/A0S-2) follows after the 13 Nov 10:30Z
    reset.
- **A0-R1 fix1 DONE 04:17Z** (`a0r1-fix1-final.md`). The Codex re-review (round 2) is still held until
  the Codex reset.
- **v3 notes:**
  - `A2-design-note.md` (04:07Z) and `A3-design-note.md` (04:25Z) are drafted;
  - A6b waits for z.ai < 50% (`v3-a-notes-chain`);
  - Codex critiques follow after the reset.
- Cleanup later via `git worktree remove`: `.scratch/t031-gate-hcf`, `t031-gate-r4`, `t031-r4v-prod7060`
  (has deliberate uncommitted src reverts), `t031-r4v-oldproof`, `t031-r4v-oldorder`.

### Update, 11 Nov 23:50Z (Opus session e4e3c05c): T031 round 4; v3 notes and phase B queued

- **HCF finished:** `H2-HCF: ALL FIXES DONE`, tip **`7060e02`** (F5).
  - The full gate is running there now: unit `t031-hcf-offline-gates`, checkout `.scratch/t031-gate-hcf`.
  - **Gate at `7060e02` (pre-R4 baseline): GREEN, 12 Nov 01:37Z.** 3,062 unit / 462 contract / 275
    integration passed, `make check: all offline checks passed`, `make pilot` exit 0. Receipts in
    `.scratch/t031-gate-hcf/.scratch/gate/`. Run 1 (no `/usr/sbin` on PATH, 2,181 setup errors) is kept
    as `check-run1-missing-usr-sbin.log`. Note: `run.sh` doesn't reset `overall.exit` at start, so read
    `check.exit`/`pilot.exit` while a run is in progress.
  - **The final Codex review (round 3) = FIX-REQUIRED** ([result](T031-fix-round/codex-review-hcf-final.md)):
    - **HD-1** BLOCKING: an unbound RECOVERY probe lets a forced resolution discard recoverable work;
    - **HD-3** BLOCKING: race tests accept translated deadlocks;
    - **HD-2** SHOULD-FIX.

    The orchestrator confirmed HD-1 and HD-3 in code.
- **Operator, 23:40Z:** **round 4, verified by the orchestrator only (no Codex)**. The remaining partials
  (HC-6, HC-9, HC-11, HB-13 broad) are **known limits**, to be re-audited before phase D's render adapter
  ([rulings](T031-fix-round/rulings-hcf-final.md)).
  - **R4 build:** [brief](T031-fix-round/h2-r4-brief.md); systemd **`t031-r4-loop`** (tag
    `dramabox:t031-h2-r4`, script `scratchpad/keep/t031-r4-loop.sh`, session e4e3c05c).
  - It starts when the z.ai 5 h window is under 50% (the 02:31Z reset), resumes across windows, and
    stops on the marker `H2-R4: ALL FIXES DONE`.
  - **Then the orchestrator:**
    1. re-runs every red/green line in `h2-r4-REPORT.md`;
    2. reads the R1 diff against spec R7;
    3. runs the full gate in a new pinned checkout.

    Pass → T031 accepted at the R4 tip, `feat/t031-pika-flex-native` fast-forwarded, A0-D based there
    (A0 = 0027). Fail → park T031.
- **A0-R1 fix1 is building** (`dramabox:a0r1-fix1`, started when the HCF loop ended). Its Codex re-review
  is held until the Codex reset (13 Nov 10:30Z).
- **v3 prep (operator: "draft phase B spec and A2/3/6b notes"):**
  - **A2/A3/A6b design notes:** GLM drafts them from [a2-note-brief.md](v3-workflow/a2-note-brief.md),
    [a3-note-brief.md](v3-workflow/a3-note-brief.md) and [a6b-note-brief.md](v3-workflow/a6b-note-brief.md).
    - systemd **`v3-a-notes-chain`** (script `scratchpad/keep/v3-a-notes-chain.sh`) runs them one at a
      time, **after `t031-r4-loop` ends** and while z.ai is under 50%.
    - Outputs `v3-workflow/A2-design-note.md`, `A3-…`, `A6b-…`.
    - The orchestrator adds rulings, then Codex critiques after the reset.
  - **Phase B spec: [phase-B-spec.md](v3-workflow/phase-B-spec.md) v0.1 DRAFT** (11 Nov 23:55Z).
    - Written from the [fact map](v3-workflow/b-factmap.md) (GLM-Flash; 6 claims spot-checked).
    - Packages B1–B6; B1 and B5 notes are critiqued first. Tests B-T1..B-T12 cover V3-AT-3/4/18/19.
    - Open items O-B1..O-B6, each with a recommendation.
    - **Next: Codex critique round 1 after the Codex reset** (13 Nov 10:30Z). Use the pattern of
      `a-critique-brief.md`.

### Update, 11 Nov 22:25Z (Opus session e4e3c05c)

- **HCF resumed at the 21:27Z reset.** F4 is committed as **`c044daf`** (HC-3, HC-4); F5 (HC-10..12) is
  building. `git diff 45e4f2a c044daf` on `budget/service.py` and `rendering/leases.py` is empty, so the
  F1 revert holds.
- **The gate and the final review are now chained:** systemd **`t031-hcf-after-done`**, script
  `scratchpad/keep/t031-hcf-after-done.sh` (session e4e3c05c). When the HCF loop ends, it:
  1. stops unless the report has `H2-HCF: ALL FIXES DONE` and the tracked tree is clean;
  2. pins `.scratch/t031-gate-hcf` (detached) at the tip;
  3. starts the full gate as unit **`t031-hcf-offline-gates`**, with receipts in
     `.scratch/t031-gate-hcf/.scratch/gate/`;
  4. launches the **final Codex review** ([brief](T031-fix-round/codex-review-hcf-final-brief.md),
     tag `dramabox:t031-hcf-final-review`, out `T031-fix-round/codex-review-hcf-final.md`), retrying on
     exit 75.

  Check: `journalctl -u t031-hcf-after-done -o cat`.
- **Codex week 88% (shared with the ICT and SFW sessions; resets 13 Nov 10:30Z).** Its remaining budget
  goes to the HCF final review only. **The A0-R1 re-review (round 2) is held until the reset**, together
  with the A1 note re-critique. Neither is on the T031/A0-D critical path: A0-D tests use a fake
  ai-route shim.
- The A0-R1 fix1 build (`a0r1-fix1-after-hcf`) still starts by itself when the HCF loop ends.
  - **Superseded 12 Nov 01:35Z:** that unit was stopped (it had only been retrying exit 75; no build ran)
    and replaced by **`a0r1-fix1-after-r4`** (script `scratchpad/keep/a0r1-fix1-after-r4.sh`, session
    e4e3c05c). The new unit waits until `t031-r4-loop` has ended and z.ai 5h < 50%, then runs the same
    build, tag `dramabox:a0r1-fix1`. Reason: R4 is the critical path and gets the 02:31Z window alone;
    the A0-R1 re-review is held until the Codex reset anyway. Check: `journalctl -u a0r1-fix1-after-r4 -o cat`.

### T031 / H-2 (benchmark recovery): build DONE, verification running

- **Build:** [h2-build-REPORT.md](T031-fix-round/h2-build-REPORT.md) is marked `H2-BUILD: ALL PACKAGES
  DONE`. Branch `feat/t031-fix3`, tip **`0e34630`** (P5), in worktree `.scratch/t031-fix3-worktree`.
- **Full offline gate:**
  - **First run at `0e34630`: FAILED at lint.** `ruff format --check` flagged 2 files.
  - Orchestrator fix: **`4e28514`**, formatting only; the new branch tip.
  - **Rerun at `4e28514`: GREEN**: 3,038 unit / 462 contract / 275 integration, `make pilot` OK
    ([receipt](T031-fix-round/gate-4e28514.md)). This is the pre-HCF baseline, not acceptance.
  - `.scratch/t031-gate-h2` (at `0e34630`) is the checkout Codex reviews.
- **Codex review** of `45e4f2a...0e34630`: [result](T031-fix-round/codex-review-h2-p4p5.md) =
  **FIX-REQUIRED**.
  - HC-1..HC-10 BLOCKING, HC-11/12 SHOULD-FIX.
  - HB-1..4 and HB-14 CLOSED; HB-5..13 PARTIAL.
  - The orchestrator verified HC-4, HC-7 and the out-of-spec canonical edits (HC-2).
- **The operator approved a fix round plus one final Codex review** (a 3rd round for the HB items).
- **Fix round HCF** ([brief](T031-fix-round/h2-hcf-brief.md), report `T031-fix-round/h2-hcf-REPORT.md`):
  - **F1 `6db5fe8`, F2 `9b736da`, F3 `e521653` are committed.** F4 (HC-3, HC-4) and F5 (HC-10..12) are
    pending.
  - The F3 stash was applied and dropped by the builder. **Branch `wip/t031-hcf-f3-stash` remains: delete
    it after HCF is accepted.**
  - **The loop is still running at 18:30Z:** systemd `t031-hcf-resume-loop`, tag `dramabox:t031-h2-hcf-r2`,
    [resume brief](T031-fix-round/h2-hcf-resume-brief.md).
    - The z.ai 5 h window was spent again at 18:13Z. The loop retries every 10 min (it stops after 30
      quota retries, 3 runs, a run with no commit progress, or the marker), so **it should resume at the
      21:27Z reset by itself**.
    - Check: `journalctl -u t031-hcf-resume-loop -o cat | tail`.
    - Marker: `H2-HCF: ALL FIXES DONE`.
  - Then: the full gate, then the final Codex review. **If that review still finds BLOCKING issues, the
    orchestrator recommends parking T031** and building V3's generic recovery (phase A3) instead.
- **After both pass:**
  - fast-forward `feat/t031-pika-flex-native` to the accepted tip (local only, never pushed);
  - A0-D then branches from that tip.
  - **The paid T031 run still needs the operator:** the $8 sign-off, the image, the weights, reference
    assets, and Botnoi voices for 2 test characters.

### v3 series workflow: specs DONE, builds started

| Doc | State |
|-----|-------|
| [SPEC-v3.md](v3-workflow/SPEC-v3.md) master | **v0.4.4 BINDING** (Codex ×2 + Goldfish applied; v0.4.2 LLM-call wording, v0.4.3 Botnoi catalogue, v0.4.4 jobs-schema ownership) |
| [phase-A0-spec.md](v3-workflow/phase-A0-spec.md) (LLM gateway) | **v0.4 READY FOR BUILD**: Codex ×3; the 3rd round was operator-approved and scoped. The build review must verify A0S-1/2 |
| [phase-A-spec.md](v3-workflow/phase-A-spec.md) (Foundations) | **v0.3**: Codex ×2. The operator chose no 3rd round; the A1, A2, A3 and A6b design notes are Codex-critiqued **before code** |

**Build order:**
1. **A0-R1**, the ai-route `dramabox-llm` role: **BUILD DONE.**
   - Worktree `/root/.claude/.claude/worktrees/a0r1-airoute`, branch `worktree-a0r1-airoute`.
   - 5 commits: `9776fb3`, `a6cf997`, `b0ce72e`, `646e42e`, `02af779`.
   - [report](v3-workflow/a0r1-build-REPORT.md).
   - **Orchestrator verification:** 62 new tests passed; `test_guards` and `test_goldfish` ALL PASS.
     `test_observability.py` fails 3 checks **identically on `main` `02b361a`**: an existing,
     load-sensitive failure, not a regression.
   - Two policy entries are `UNCONFIRMED` (the remote-settings cache path, the built-in extension
     inventory), so the role **fails closed** until the §7 live qualification.
   - **Codex review round 1 = FIX-REQUIRED:** [RR-1..15](v3-workflow/codex-review-a0r1.md).
     - 6 BLOCKING: dedupe overwrites and races, nonzero exits bypassing the isolation check, error
       results classed `SUCCEEDED`, unbounded waits, executable credential helpers allowed in policy.
     - 9 SHOULD-FIX.
   - **Fix round 1** ([brief](v3-workflow/a0r1-fix1-brief.md), every RR accepted, with rulings):
     - scheduled as systemd timer **`a0r1-fix1-after-hcf` (16:31Z)**;
     - it waits until the HCF resume loop is no longer active (one Drama Box GLM build at a time), then
       runs once (tag `dramabox:a0r1-fix1`);
     - script `scratchpad/keep/a0r1-fix1-after-hcf.sh` (session 21694f19);
     - marker `A0-R1 FIX1: ALL DONE` in the report.
     - **Then a Codex re-review (round 2 of 2).**
   - After ACCEPT: merge into `/root/.claude` `main`, staging only `scripts/ai_route.py`, `models.json`
     and `scripts/tests/ai_route/`. Never `git add -A` there (auto-logger churn).
2. **A0-D**, the drama-box half (gateway, `LlmStep`, migration 0027):
   - **The brief is written:** [a0d-build-brief.md](v3-workflow/a0d-build-brief.md), packages D1–D3.
   - **Settle its base before launch:** the accepted T031 tip (A0 = 0027), or `feat/microdrama-m0-m4` if
     T031 is parked (A0 = 0026).
   - Launch: `ai-route build <brief> -w a0d-gateway --effort xhigh`.
   - the operator installs the systemd unit, group 64010 and directories;
   - the live qualification (≤5 calls) needs the operator's OK.
3. **Phase A**, packages A1 → A2 → A3 → A4 → A5 → A6a → A6b → A6c.
   - **A1 note** ([A1-design-note.md](v3-workflow/A1-design-note.md)):
     - v1.1 was GLM's draft, with orchestrator rulings in §12.
     - The Codex critique is **REWORK**: [N1-1..18](v3-workflow/codex-a1-note-critique.md), 13 BLOCKING.
     - **GLM revision v1.2 is done** ([brief](v3-workflow/a1-note-r2-brief.md)); §13 maps every N1
       finding.
     - **Next: the Codex re-critique (round 2 of 2), deliberately held until the Codex week resets
       (13 Nov 10:30Z).** The Codex week was at 85% on 11 Nov; it is kept for the HCF final review and the
       A0-R1 review. Use the brief pattern of `a1-note-critique-brief.md`, scoped to N1-1..18 and the new
       defects.
     - Then the A1 build. **A1 can't build before A0-D**
       (migration 0027) exists.

### Next session: do these in order (written 11 Nov 18:35Z)

1. **Check the two overnight units:**
   - `systemctl status t031-hcf-resume-loop a0r1-fix1-after-hcf`;
   - `journalctl -u t031-hcf-resume-loop -o cat | tail`;
   - `journalctl -u a0r1-fix1-after-hcf -o cat | tail`.

   The A0-R1 fix waits for the HCF loop to finish, then runs once.
2. **When HCF has `H2-HCF: ALL FIXES DONE`:**
   1. Run the full offline gate on its tip, in a **new pinned detached checkout** (copy
      `.scratch/t031-gate-h2b/.scratch/gate/run.sh` and change the paths; unit name
      `t031-hcf-offline-gates`).
   2. Then the **final Codex review**: round 3 for the HB items, operator-approved. Scope `4e28514...<tip>`
      against `codex-review-h2-p4p5.md`.
   3. **If it is still BLOCKING: recommend parking T031 to the operator.**
3. **When A0-R1 has `A0-R1 FIX1: ALL DONE`:**
   1. Re-run the 4 new test files plus the 3 legacy scripts (`test_observability` already fails 3 on
      `main`).
   2. Then the Codex re-review (round 2 of 2).
   3. On ACCEPT, merge into `/root/.claude` `main`, staging only the A0-R1 paths.
4. **After the T031 decision:** settle the A0-D base and launch [a0d-build-brief.md](v3-workflow/a0d-build-brief.md).
5. **From 13 Nov 10:30Z (the Codex week reset):** the A1 note re-critique (round 2 of 2).
6. **Quota at 18:30Z:**
   - Claude week 70%, **off pace** (7.7%/day vs the 8% rule), so start the next session as `cms glm` or
     Codex unless the pace recovers;
   - Codex week 88% (resets 13 Nov 10:30Z);
   - z.ai 5 h spent (resets 21:27Z).
7. **Cleanup later, via `git worktree remove`:**
   - `.scratch/t031-gate-h2`, `.scratch/t031-gate-h2b`, `.scratch/t031-review-r3`,
     `.scratch/t031-verify-h2b`, `/tmp/t031-luna-redcheck`;
   - the stray `.scratch/a1-note-reflow.py`;
   - after acceptance, the branches `wip/t031-hcf-f3-stash` and `worktree-a0r1-airoute` (once merged).

### Operator to-dos

- **Botnoi catalogue:** add only the marketplace/Studio voices the public API lacks (elderly, monk, other
  archetypes) to `v3-workflow/botnoi-v4-voices.csv`.
  - The API voices are auto-imported (snapshot: `v3-workflow/botnoi-api-speakers-2026-11-11.csv`, 443
    voices, 162 Thai).
  - **Confirm the orchestrator's default:** community voices need per-voice approval (DECISIONS "D2
    update").
- Rotate the Dramabox Bot token before go-live.
- ~~DNS for dramabox.aivora.agency~~: **done** (Cloudflare, resolves to proxied A records). The app route
  (Coolify/Traefik) comes with phase A6c.
- ~~Commit the v3 docs~~: **done**, `5d79ae8` on `feat/microdrama-m0-m4` (local; not pushed).

### Routing rules in force

- Opus orchestrates and specs; GLM builds (`ai-route build`); Codex critiques and reviews (`ai-route
  critique|review`).
- At most 2 Codex jobs at once.
- **Two review rounds, then ask the operator.**
- No polling: background watchers only.

---

Read `/root/.claude/CLAUDE.md`, this file, [SPEC.md](SPEC.md),
[task_breakdown.md](task_breakdown.md) and [task_status.csv](task_status.csv)
before work. This handoff records the current checkout; chat history is not a
deployment receipt.

## Current gate result — verified 7 November 2026

Full `make check` has finished with exit2: unit2879passed, contract462passed;
integration258passed,8failed,4setup errors. `make pilot` was NOT_RUN.
Failures include hardcoded migration-tail expectations after adding0026 and actual
missing delete/truncate/non-integer safeguards on new benchmark tables. These are
open failures, not acceptance. Diagnose/fix them narrowly before rerunning affected
checks; do not rent a Pod or treat the image/124-test receipt as live readiness.

## Routing — 9 November 2026 (supersedes the 6 Nov override below)

Operator, 9 Nov: an Opus session orchestrates and routes through `ai-route`. GLM builds;
Codex reviews code it did not write; GLM reviews the Codex-written native harness. The
native harness's 81 files are now committed as WIP `048cc05` on
`feat/t031-pika-flex-native` (local only). [Fix round 1](T031-fix-round/fix1-REPORT.md)
DONE `c6e19e0`+`2ceb341` (the 12 integration failures; focused files green, full gate
not yet rerun). [Codex review of `13da3e2..0851374`](T031-fix-round/codex-review-canary-night.md)
= FIX-REQUIRED, 3 BLOCKING (billing rounding, duplicate pod create, unredacted
diagnostics) + 3 SHOULD-FIX; [rulings](T031-fix-round/rulings-canary-night.md).
[Fix round 2](T031-fix-round/fix2-REPORT.md) DONE `9197c52..d971435` (CN-1..CN-6,
focused suites green). Full `make check`+`make pilot` at `d971435` still running (unit `t031-fix2-offline-gates`, receipts in worktree `.scratch/gates-fix2/`). [Codex re-review round 2](T031-fix-round/codex-rereview-fix2.md) = FIX-REQUIRED (CN2-1/2 BLOCKING, CN2-3/4 SHOULD-FIX); [GLM harness review](T031-fix-round/glm-review-harness-REPORT.md) = FIX-REQUIRED (H-1 live-path bind crash, H-2 no UNKNOWN reconciler; 4 SHOULD-FIX, 3 NIT). Full gate at `d971435`: [2,924 unit / 462 contract / 274 of 275 integration](T031-fix-round/gate-d971435.md); the one failure is the repair-media-chain ffmpeg test timing out under host load (passes in 304 s alone), not a regression. Operator approved a bundled round 3 (10 Nov): [fix3](T031-fix-round/fix3-brief.md) in worktree `.scratch/t031-fix3-worktree` (branch `feat/t031-fix3` from `d971435`; fast-forward `feat/t031-pika-flex-native` to it after acceptance). GLM committed CN2-1..4, H-1, H-2 (`726a56e..628fe5b`); at z.ai 81% it was stopped and [Luna](T031-fix-round/fix3-luna-brief.md) took H-3..H-9. Review split: Codex round 3 on the GLM commits, GLM review on the Luna commits. Then one full gate at the fix3 tip, run while the host is quiet. **10 Nov update:** [Codex round 3](T031-fix-round/codex-rereview-r3.md) CLOSED CN2-1..4 and H-1; H-2 PARTIAL with 3 BLOCKING (CN3-1..3, verified; CN3-3 can release protection for an existing pod). Luna's H-3..H-9 are committed by the orchestrator as WIP `82135d4` (UNVERIFIED: no red baselines; its sandbox could not commit or open DB sockets). **Operator decision: full H-2 spec first** (Opus spec, then Codex critique, then GLM build, then Codex review) before any paid run. Code map done ([h2-codemap.md](T031-fix-round/h2-codemap.md)); **spec drafted: [T031-H2-recovery-spec.md](T031-H2-recovery-spec.md)** (RECOVERY world mode, one unresolved-items gate, recover-before-destroy, single-transaction create resolution, replayable sample resolution, AT-1..AT-12). Codex critique of v1 = [REWORK](T031-fix-round/codex-h2-spec-critique.md) (SC-1..SC-14, all accepted); **spec v2 written** (canonical-derived U1–U6, durable recovery deadline, shared lock order incl. billing wrapper, storage released only at sweep finality, contradiction incident path, fail-fast kept, AT-0..AT-26). Codex re-critique of v2 (round 2 of 2) = [REWORK with exact wording](T031-fix-round/codex-h2-spec-recritique.md) (R1–R8, SC2-1..3); operator chose: fold wording into **v3 and build** (no 3rd critique; Codex reviews the build vs v3). **H-2 build (10 Nov 16:40Z): P1 `0bad31b`, P2 `67500b6`, P3 `2ec18f8`+`3a5710d`+`45e4f2a` committed; orchestrator re-ran P1–P3 part 1 = 151 passed. r3 loop (systemd `t031-h2-resume-loop`) now on P4. In parallel: [Codex review of P1–P3](T031-fix-round/codex-review-h2-p1p3-brief.md) (pinned checkout `.scratch/t031-verify-h2b` @ `45e4f2a`) and [GLM review of Luna `82135d4`](T031-fix-round/glm-review-luna-brief.md). Orchestrator = session aivora-69; aivora-cf is holding.** Original: [GLM xhigh H-2 build](T031-fix-round/h2-build-brief.md) in `.scratch/t031-fix3-worktree`, packages P1–P5, progress + "Resume here" in `T031-fix-round/h2-build-REPORT.md`. Deferred: GLM review of Luna `82135d4` (z.ai budget). Queued for the z.ai reset at 05:14Z: [GLM review of Luna `82135d4`](T031-fix-round/glm-review-luna-brief.md). Luna probe: 215 passed (green only).
Codex's own 9 Nov summary of what is still needed before a paid run: a pullable image,
about 42 GB of weights, verified reference assets, an approved configuration and cap,
then the controller runs three screening clips before the remaining 21.

## Operator routing override — 6 November 2026 (historical)

Use native Codex for all T031 Goldfish/build/review work, no ai-route. Native EGM
review completed; R1/R2 code fixes were independently accepted. Runtime image and
native binding/runner code are built in `.scratch/t031-native-worktree`, branch
`feat/t031-pika-flex-native`, base0851374; uncommitted/unmerged and **NEEDS REVIEW**.
Latest focused group:124passed. Full offline checks/pilot are running under the
CPU-limited durable unit documented in [resume](T031-STEPS-1-3-RESUME.md).
Native reviewer/world/runner workers hit a usage limit; interrupted review is NOT
acceptance. Paid provider effects, model downloads, pushes and publishing remain
unauthorized. Old GLM routing below is historical for this work.


**11 Nov ~04:45Z, operator: "Run goldfish before the H2."** The H-2 resume loop (systemd `t031-h2-resume-loop`) was **stopped**. Its P5 work-in-progress is left uncommitted in `.scratch/t031-fix3-worktree`, and the resume brief handles it. Goldfish on SPEC v0.2.x auto-starts at the z.ai reset (06:22Z). After Goldfish, aivora-69 relaunches the H-2 resume (tag `dramabox:t031-h2-build-r3`, brief `T031-fix-round/h2-build-resume-brief.md`).


**11 Nov, 07:30Z: v3 MASTER SPEC v0.4 is BINDING** ([SPEC-v3.md](v3-workflow/SPEC-v3.md); v0.3 archived). Goldfish findings are applied (reuse of JobService/ProviderOperation/UsageReceipt instead of new systems; a single obligation ledger; all 68 R-IDs and AT-1..34 assigned once, verified by script). Next: phase specs A0 + A (Opus), then a critique each, then GLM builds after H-2. H-2 resumes by systemd timer `t031-h2-resume-loop2` at 11:25Z (operator: start at the z.ai reset).

## Drama Box v3 workflow spec — started 11 Nov 2026

The operator defined a 10-step series workflow (Script Maker → LOCK → bible → all-episode builder → STORY LOCK → character bible with picks, voices, props, locations and wardrobe → CAST LOCK → shotcaller directing → Pika H3 Flex render with the voice reference → edit with background music, SFX and transitions → metadata drafts → Gate 2 → teaser), with a UI at dramabox.aivora.agency. Decisions and the source of truth: [v3-workflow/DECISIONS.md](v3-workflow/DECISIONS.md). Fact-gathering is running (Codex): `v3-workflow/factmap.md` and `v3-workflow/joey-digest.md`. Requirements + operator answers done ([REQUIREMENTS.md](v3-workflow/REQUIREMENTS.md)); **spec drafted: [SPEC-v3.md](v3-workflow/SPEC-v3.md)** (phases A–G, V3-AT-1..17, LLM subscription-first pilot P0–P2). Codex critique of v0.1 = [REWORK, 34 findings, all accepted](v3-workflow/codex-spec-critique.md); **SPEC v0.2** (master spec + per-phase specs A0, A–G; §19 maps every finding). Queued: Goldfish review of v0.2 (auto-starts when z.ai < 45%; reports in `v3-workflow/goldfish/`), then Codex re-critique (round 2 of 2). Operator purchases pending: a paid ElevenLabs plan (free tier now), a Dramabox Bot token (BotFather). Joey's skills (markdown only, no licence stated) are kept at the orchestrator scratchpad `keep/joey-skills/`.

## Who orchestrates (from 3 November 2026)

**GLM-5.3 is the orchestrator.** The Opus weekly limit stays under the 8%/day
pace rule, so a GLM session owns this workstream: GLM writes the specs, briefs
and rulings on review findings; builds go through `ai-route build`. These rules
apply:

- One GLM build at a time; the orchestrator and its builds share one z.ai 5h
  window with every other session's builds. Before every launch, check
  `ai-route --status --all` and `ai-route --quota`. Exit 75 = retry at the
  reset time, never swap models.
- Reviews go through `ai-route review` (Codex). Codex never reviews code it
  wrote; GLM wrote all of T045. A review cycle is capped at two rounds
  (review + re-review); a third round needs the operator's explicit approval
  (the T045 close-out used all three, 4 Nov).
- Headless briefs must not contain deletion verbs (`rm`, `git rm`,
  `git clean`, `git reset`, `find -delete`). A hook holds them for 10 minutes,
  then refuses. Long reports go to a separate report file, because ai-route
  overwrites `--out` with the job's final message — and a Codex reviewer's
  sandbox refuses file writes, so tell it to put the full report in its final
  message.
- The Codex reviewer cannot run `systemd-run` (`Operation not permitted` in its
  sandbox): it reviews from code, AST diffs and in-memory probes. The
  orchestrator re-verifies BLOCKING claims in code and runs the gates itself.

## Checkout and safety

- Repo `/root/AIVORA/drama-box`, branch `feat/microdrama-m0-m4`, HEAD
  `0851374`. At this inspection it is 24 commits ahead of the locally recorded
  remote ref and zero behind. No remote fetch or push was performed.
- Existing untracked `.scratch/` and `microdrama/evidence/provider-qualification/`
  are preserved. The live qualification JSONs are not tracked; pushing code alone
  does not back them up. Contract package remains **2.15.0**; contract/generated
  artifacts are guardian-owned.
- A real RunPod lifecycle canary completed on 5 November using a **stub sampler**.
  Its invoice was recorded MATCHED and its lease BILLED. This is not real model,
  Thai-quality, actual-episode or publication qualification. Last recorded pod
  cleanup was successful; this inspection did not query the current provider fleet.
- T046 staging remains OFFLINE_MOCK only. T032–T035 have not been qualified.
- Current preparation is docs/research only; no paid calls, pod creation, production
  database writes, publishing or pushes are authorized by the benchmark draft.

## Board state and verification

T001–T030 accepted; T036–T048 recorded DONE. T045's 4 November independent
acceptance remains valid for its reviewed scope. **T031 is IN_PROGRESS:** lifecycle
canary complete; real Pika H3 Flex/Thai/rights/cost qualification remains open.
T032–T035 are TODO. The later canary-night code delta needs a separate independent
review receipt; do not extend the earlier ACCEPT to cover it.

The latest inspected historical full-check log `.scratch/makecheck-final3.log`
ends **all offline checks passed**, EXIT=0: **2,781 unit / 462 contract / 270
integration**, lint/format passed. This predates `9b133f1`'s invoice-window fix;
no later full-suite receipt was located. No test suite was rerun during the
6 November documentation preparation. The last recorded `make pilot` is the
4 November T045 receipt below (synthetic only). The reported order-sensitive
repair-media-chain test remains a separate follow-up.

## T045 close-out record (2026-11-04)

The full record (reviews, rulings, briefs, reports) is
[T045-fix-round/](T045-fix-round/README.md). In short:

- Sessions 1–7 (`488ba9e..1ce71cb`, 45 commits) fixed every A/B review ruling
  and every later finding, tests-first red→green, evidence per ID in
  `microdrama/evidence/T045.md`.
- The post-round-2 fixes were verified by an operator-approved **three-round
  Codex cycle** on 4 Nov: round 1 found CR-1..CR-8 (4 BLOCKING; fixed in
  session 6), round 2 found a CR-3 residual + CR-9 (both BLOCKING; fixed in
  session 7), round 3 (operator-approved past the two-round cap) **ACCEPTED**
  with zero new findings and all pre-existing tests AST-identical
  ([rereview-t045fix7.md](T045-fix-round/rereview-t045fix7.md)).
- The orchestrator re-verified every BLOCKING claim in code before ruling,
  confirmed both session reports' check-out (commits, clean tree, secrets
  scans of the transcripts, tmp perms, no canary-objects), and re-ran the full
  gates itself at each session HEAD.
- The canary runbook is at the final CLI
  ([T045-live-provider-runbook.md](T045-live-provider-runbook.md)); the T031
  packet §1/§5 now carries the exact command lines.

## T031 canary close-out

Run 14 completed 5 November: reserve → owned pod → endpoint → schema MATCH →
two stub test videos fetched/checksummed → verified termination. The later
console invoice matched and the final sweep settled the lease BILLED at 15:45 UTC.
Run-14 pod cost: **35,753 micro-USD = 35,174 GPU + 579 disk**; the lease settlement
is 35,174 micro-USD. All-night spend is still approximately $0.9 in the narrative,
not an exact reconciled total. Do not rerun completed billing steps or rewrite the
original pending-billing completion JSON.

[Close-out and review coverage](T031-canary-closeout.md) records source hashes,
limits, the prior test receipt and the later review gap. The older
[T031-preparation.md](../../microdrama/evidence/T031-preparation.md) contains the
historical attempt log. Its earlier preparation/open-defect paragraphs are
superseded by the dated close-out, not current blockers.

## Steps1–3 native implementation status

[Resume and exact next work](T031-STEPS-1-3-RESUME.md) is the current execution
front door. [Receipt](t031-benchmark/native-build/current-receipt.json) records
81-file snapshot, image ID,124-test result and running full-gate unit.

The code-only image exposes16 real native CPU node schemas without weights.
Contract package is2.16.0 in the isolated worktree; main checkout remains2.15.0.
The24-sample connected offline fixture uses canonical jobs/holds/leases/recovery,
not real H3 quality. Native binding/world/runner/CLI review and full gates remain
outstanding; no new milestone or live qualification has been accepted.

## What remains, in order

1. **Pika H3 Flex native-audio preparation:** operator-selected model on
   6 November; no default external TTS or model substitution. The
   [benchmark packet](T031-benchmark-packet.md) contains official source/workflow
   pins, eight Thai shot scripts × three seeds, proposed quality criteria and an
   **unsigned $8 new-exposure envelope** for one Ref2VA 480p configuration.
2. Close the preparation gaps before requesting paid-run approval: independent
   review of `13da3e2..0851374`, compatible real-model image/binder, A40 fit,
   rights/access and reference/voice evidence, evaluator coverage and a durable
   shared-budget execution path for 24 samples. The existing canary permits only
   three attempts globally and is not that execution path.
3. Reconcile prior spend and remaining account allowance, refresh the actual quote,
   pin runtime image/schema/prompts/references and hard stops, then request approval
   of the exact executable run. The historical $5 canary approval does not authorize
   the benchmark. Pika Flex uses the H3 community weight license; intended global
   release rights remain unresolved and must be recorded honestly.
4. T032 controlled real account tests → T033 first actual episode through existing
   Gate 1/Gate 2 → T034 ten qualifying episodes plus seven-day windows → T035 final
   operational handoff. These remain separate live gates.
5. Optional operator-decided domain setup: `deployment/staging/DOMAIN-RUNBOOK.md`.

The earlier T045 push through `13da3e2` is complete. Later canary-night changes are
local according to the stored remote ref; no new push is performed or approved here.
A benchmark preparation packet, source pins and a stub canary are not live quality
or production acceptance.

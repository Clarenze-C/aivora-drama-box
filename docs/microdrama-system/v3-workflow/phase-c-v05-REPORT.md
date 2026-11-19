PHASE C v0.5: DONE

# Phase C spec v0.5 — Opus review + operator rulings applied (report)

Job: docs-only, 19 Nov 2026. Inputs: `opus-review-phase-C.md` (verdict SOUND WITH FIXES;
BLOCKING 5 · SHOULD 7 · CUT 4 · OPERATOR 2 — 18 findings) and `DECISIONS.md` §"Opus spec reviews:
scope cuts and decisions", **"Phase C" (operator, 19 Nov)**. Files changed:
`phase-C-spec.md` (v0.4.1 → v0.5) **only**. `SPEC-v3.md` is **unchanged**: unlike E (§4.7), F (§15)
and G (§16.3), no Phase-C ruling names a SPEC-v3 edit. Nothing committed (the orchestrator commits
on accept).

**Counts: 18 findings applied, 0 skipped** (OC-1…OC-12, OC-C1…OC-C4, OC-O1, OC-O2), plus the two
accepted cross-phase fold-ins (OF-3, OG-3/GD5). Rulings taken: OC-O1 (B), OC-C2 (A), OC-C4 (A),
OC-C1 (keep, B), OC-C3 (keep, B); OC-O2 is answered by those three.

## Findings

| ID | Severity / ruling | Applied | Sections changed |
|----|-------------------|---------|------------------|
| OC-1 | BLOCKING | ✅ | §1 item 2 (exact replacement: either authority may come second; the helper is the job `cast_v3.enter_casting`; two triggers, CD7 + the Approve-setup route; LOCK-ORDER sequence; no-op rules); §2.2 **CD7** (new row); §4 initial-generation bullet rewritten to the job shape; §10 `cast_v3.enter_casting` row (new); §12 cast-overview row; C-T3 (exact replacement: **both orders**, each enqueues once, concurrent triggers once, tracer clean) |
| OC-2 | BLOCKING | ✅ | §3 (exact replacement: the **step-4 proposal**; cap 0 → `approve_setup_budget(amount, step_caps)`; cap > 0 → `amend_account_cap` step delta; SEASON-envelope refusal; `step_04` headroom rule); §12 (button covers both branches); §15 O-C3 (both approval paths); C-T14a (exact replacement: both branches exercised; over-envelope raise refused) |
| OC-3 | BLOCKING | ✅ | §8 Approve conditions (exact replacement: **two budget blockers live in `conditions(tx, …)`** — (i) A2's `forecast_gate_blockers` verbatim, (ii) C's `cast_step04_blockers`); §3 (exact replacement: step-4 projection vs `step_04` cap; season-level check is A2's); **C-T13d** asserts each blocker separately |
| OC-4 | BLOCKING | ✅ | §10 `cast_v3.open_cast_lock` row (exact text); §8 gate (exact addition: every binding-input mutation supersedes + enqueues `open_cast_lock`; opening only in that job); §11 note under the table; §8 opening ("only through the job"); C-T13c (vote-after-open supersedes; job reopens; old `activation_id` refused) |
| OC-5 | BLOCKING (LOCK-ORDER ruling requested) | ✅ | **§10.1 Lock order (new)** — exact (a)–(d) text incl. the V1-LOCKFIX (K1/K1b) guard and the requested rank-4-tail ruling; every "phase-A §6"/"A's lock order" citation swept to §10.1/LOCK-ORDER v1.3 (§8 lock transaction, §1.9, §8 R-12.1); header dependency line names LOCK-ORDER.md v1.3; C-T13e (decide vs vote, decide vs extension-episode creation, two connections, tracer clean) |
| OC-6 | SHOULD | ✅ | §9 write path (exact replacement: acceptance through A3's `collect_paid_result`, one caller-owned transaction; `record_stale`; bytes/inspection before the transaction; `voice_intake` via `fence_classify`) |
| OC-7 | SHOULD | ✅ | §2.2 **CD8** (new row, exact rule: CHECKs F-extendable; every C reader selects only the twelve §2 kinds by explicit allowlist); C-T13b (a THUMBNAIL row changes neither binding nor resolution) |
| OC-8 | SHOULD | ✅ | §1.9 (exact replacement: every V3 episode stamped by **its own scope's** lock; extension episodes created at extension STORY LOCK, **not** adopted; adopt-at-insert = inside a `CAST_LOCKED` scope only, i.e. the A4 amendment; **CD9**, A4-owned); §2.2 **CD9** (new row); §8 R-12.1 matched; §18 alternatives row; C-T13e tests the A4 path |
| OC-9 | SHOULD | ✅ | C-T12 inspection half (exact Proves replacement: default = one `PENDING_HUMAN` per check per candidate, never PASS; human FAIL blocks Approve; test-world fake detector through the same seam) |
| OC-10 | SHOULD | ✅ | C-T6 (exact replacement: temp dir stands in for the canonical parent; `unlink`+recreate and `os.replace` both raise typed BLOCKED; deployment topology is a qualification check, not `make check`); §5 mount clause; §17 row 3 |
| OC-11 | SHOULD | ✅ | §14: C-T13 split into **C-T13a–f** (a resolution/voice refusals; b hash preimage; c supersede/reopen; d budget blockers; e scope stamping + two-connection races; f C9b import), old wording kept minus moved parts; refs updated: §4→C-T13a, §8 R-12.1/§16→C-T13e, C-T11→C-T13a/f, C-T14a→C-T13d, §13 C9 gate→C-T13a–e, C9b→C-T13f |
| OC-12 | SHOULD | ✅ | header erratum paragraph (master §10.0 + A3 §5.2 list `sfx`+`music` lanes; C builds one `media` lane; erratum to the master owner) |
| OC-C1 | CUT — **keep, B** | ✅ (no change) | C9b season-2 import stays in C, as ruled; R-12.5 stays owned; C-T13f carries its assertions |
| OC-C2 | CUT — **(A)** | ✅ | §5 crash/in-flight safety: **Drama-local** recovery admission (Drama's own `provider_operations` reconcile to terminal/`NOT_FOUND` before any new Drama submit); §5 shared inode: ARISA keeps flock only, the shared protocol is no longer a live prerequisite; C-T6 kills a **Drama** holder only; §13 C3 row; §17 rows 1; §13 "Deferred after the pilot" row. Supersedes Codex's PC5-2; operator's reason recorded (free credits ⇒ overlap costs no money) |
| OC-C3 | CUT — **keep, B** | ✅ (no removal) | The adoption helper and its rollback/concurrency test stay in C9; OC-8's clarification applies on top (the tested path is the A4 amendment) |
| OC-C4 | CUT — **(A)** | ✅ | §7: the API half loads **once** from `botnoi-api-speakers-2026-11-11.csv` through the operator-CSV import path (`source` from its column, `last_verified = 2026-11-11`); §2.2 CD6 struck and marked deferred; §10 `botnoi_refresh` row removed with a note; §10 fence bullet; §1 item 4; §13 C6 row; §17 drift row; §13 "Deferred after the pilot" row. Narrows DECISIONS "D2 update" for the pilot (API = a named source, captured once) |
| OC-O1 | OPERATOR — **(B)** | ✅ | O-11 stored **verbatim with no territory text** ("; territories WORLDWIDE" removed from the string); `territories` a separate field = release markets (`TH`): §1 item 5, §7 rights (string + default sentence), §17 exposure row |
| OC-O2 | OPERATOR | ✅ (no separate edit) | Answered by the OC-O1/OC-C2/OC-C4 rulings; both cuts are applied with the operator's chosen options and no further judgment |

### Folded-in cross-phase requests (already accepted for C)

| Source | Applied | Sections changed |
|--------|---------|------------------|
| **OF-3** (F v0.5 report; DECISIONS "Cross-phase follow-ups"; F §5's pinned carrier text) | ✅ | §8 step 5: every C episode enumeration (stamping, §1.9 adoption resolution, `cast_binding`) filters `release_carrier IS NULL` — F's carriers (≥ 9000, FD7) are never C's |
| **OG-3 / GD5** (G v0.5 report; DECISIONS "Cross-phase follow-ups"; G §2.2 GD5, §7.2, O-G3) | ✅ | §2.2 **CD10** (the C-side register entry G requested): the provisional rate-card quote stands in as `image_price` for the pilot season's initial-batch `cast_v3.generate` jobs only — named, on the forecast panel, `SEASON_SETUP`-bounded, **never** a re-roll/generate-next (typed O-C4 BLOCKED); built in C3; §3 forecast paragraph; §5 live-switch parenthetical; §13 C3 row; §15 O-C4; C-T14b; §17 forecast row |

## Judgment calls (edits beyond a finding's exact text)

1. **OC-1 §4/§12 (no exact text given):** both carried the same false premise as §1 item 2, so each
   was minimally rewritten to the `cast_v3.enter_casting` job shape (two triggers, no-op rules).
2. **OC-1 trigger (b) generalised in §4/§10/§12** to "after `approve_setup_budget` **or the §3
   `amend_account_cap` raise** commits": OC-2 (same pass) makes the funding command one of two.
   §1 item 2 keeps the finding's exact sentence.
3. **OC-1 CD7 row** written in CD5's "requested as a B contract delta" pattern (the finding names
   the crossing but gives no register-row text); a §10 row for `cast_v3.enter_casting` was added so
   the jobs table stays complete.
4. **OC-2 §12/O-C3:** both were named as locations without exact text; updated to name both
   approval branches for consistency with §3's replacement.
5. **OC-3 blocker (ii) left exact:** §3's GD5 sentence defines the provisional quote as standing in
   for `image_price` for the pilot initial batch, so (ii)'s "unknown" reading stays consistent
   without touching the exact text.
6. **OC-4 placement:** the exact "Every binding-input mutation…" text was added in §8's gate
   paragraph; §11 got one paragraph under the table instead of per-row edits, and the vote row's
   "starts no work" became "starts no generation work" (a vote now enqueues `open_cast_lock`).
7. **OC-7's C-T13 clause landed in C-T13b** (OC-11's split): the inert-THUMBNAIL assertion covers
   hash and resolution together, both asserted there.
8. **OC-8:** §8's R-12.1 paragraph, the regression-test sentence and §18's alternatives row were
   rewritten to the A4-path scope ("Make §8 match"); §1.13 and §8 step 5 already said the right
   thing and were left alone. The operator kept the helper (OC-C3 keep-B), so both the clarification
   and the helper's test remain — the finding's "or take OC-C3" branch resolves to "keep and
   clarify".
9. **OC-9:** the exact Proves text applied with a trailing "(OC-9; PC-13's separate recording rule
   holds)" so the old text's PC-13 traceability survives.
10. **OC-10:** §5's mount clause and §17 row 3 rewritten to match C-T6's replacement (exact text was
    given for C-T6 only).
11. **OC-C4 CD6 row kept (struck, marked deferred)** rather than deleted: numbering CD1…CD10 stays
    stable and §7/§10/§13 reference CD6; the deferred form's registered shape (untracked,
    calendar-day replay identity) is preserved in the row and the §10 note.
12. **GD5 as CD10:** G's report asked for "a C-side register entry"; §2.2 is C's register, and the
    exception crosses A2's "unknown price = refused" admission rule, so it is registered there with
    §3/§5/§13/§15/C-T14b/§17 aligned to it.
13. **OF-3 as one rule at §8 step 5** covering all C episode enumerations, rather than edits at each
    query site (the spec names no others).

## Deferrals (new §13 subsection "Deferred after the pilot", same convention as E/F/G)

| Deferred item | Owning package |
|---|---|
| ARISA-side shared recovery-admission protocol — PC5-2's ARISA half (OC-C2, operator 19 Nov; ARISA keeps flock only; reason: free credits ⇒ an overlap costs no money) | a post-pilot **card** (ARISA-side adoption, coordinated with the ARISA owner) |
| Live Botnoi catalogue refresh — `cast_v3.botnoi_refresh`, its CD6 global-maintenance exception, the calendar-day replay record (OC-C4, operator 19 Nov; the pilot loads the 2026-11-11 snapshot once) | a post-pilot **card** |

Kept in C despite the cuts: C9b season-2 import (OC-C1 keep-B) and the adopt-at-insert helper in C9
(OC-C3 keep-B).

## Cross-phase requests (changes a finding asks of another phase — NOT edited here)

1. **B (review 22 Nov):** the STORY LOCK APPROVE callback gains one enqueue of
   `cast_v3.enter_casting` in the decision transaction, after the `v3_episode_story_bindings`
   write (**CD7**, OC-1) — a B register delta for B's owner to confirm.
2. **B (review 22 Nov):** builder/extension numbering refuses episode numbers ≥ 9000 (OF-3, F §5's
   pinned text; DECISIONS "Cross-phase follow-ups" already records it).
3. **A4:** the episode-count amendment's apply transaction calls the adoption helper with the
   creator's `tx`, before the creation transaction commits (**CD9**, OC-8) — A4-owned.
4. **LOCK-ORDER (orchestrator ruling, LOCK-ORDER §8):** add §10.1 (c)'s C-row order
   (`identity_locks → identity_lock_assets → reference_versions → characters → voices →
   voice_uploads → cast_pick_items`) as rank-4 tail rows (OC-5's requested ruling, kept verbatim in
   §10.1).
5. **V1-LOCKFIX workstream (orchestrator, build order):** C9 must not call V1
   `IdentityLocks.create_lock` or `ReferencesService._claim` until V1-LOCKFIX (K1/K1b) has landed
   (§10.1 (d), OC-5).
6. **Master/SPEC-v3 owner (errata, not edits):** master §4.4.4 items 3–4 "per expression" (still
   open from v0.2) and master §10.0's `sfx`+`music` lanes vs C's one `media` lane (OC-12).
7. **Mission Control (orchestrator, at accept):** file the two post-pilot cards above (OC-C2's
   ARISA-side protocol; OC-C4's live Botnoi refresh + CD6).
8. **F:** no F edit requested — CD8 registers F's FD1 from C's side (OC-7); F v0.5's pinned text
   already carries the C/D/E exclusions. **D/E:** carrier exclusion in work selection is theirs
   (OF-3), already routed through F's report.

## Verification

- Cross-references re-resolved: CD1–CD10 all defined in §2.2; `cast_v3.enter_casting` /
  `cast_v3.open_cast_lock` defined in §10; §10.1 cited from §1.9, §8 (twice), C-T13e; C-T13a–f
  referenced from §4, §8, §11 (C-T11), §13 (C9/C9b gates), §14 (C-T14a), §16 — no bare `C-T13`
  left; no `WORLDWIDE` inside the verbatim basis string (one mention remains, in §1 item 5's
  explanation of the removal); no "A's lock order"/"phase-A §6"; `botnoi_refresh` appears only in
  deferral notes.
- Markdown tables validated (scripted pipe-count check): 17 tables, no malformed rows beyond the
  pre-existing v0.2 `C-3` drop-note row (untouched).
- `git status`: only `phase-C-spec.md` modified by this job; `SPEC-v3.md` and every other file
  untouched; nothing committed, no code, tests, `rm` or stash.
- Not run (docs-only job): `make check`.

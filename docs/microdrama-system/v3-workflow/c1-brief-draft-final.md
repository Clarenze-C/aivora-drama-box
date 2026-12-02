C1 BRIEF: DONE

(Opus 29 Nov ~02:30Z: OR-1 A, OR-2 A, OR-3 A, OR-4 B, OR-5 A+(i), OR-6 A; LO-1 prerequisite carried by C1 as P0.5 commit (2). See C1-design-note.md "Opus rulings" and DECISIONS 29 Nov. GLM's original first line was `C1 BRIEF: NEEDS RULING`.)

The note is v0.2 (dated `v0.2 critique applied` change log; edits tagged [c1]–[c13]); `c1-build-brief.md` and `chains/c1.toml` are revised to match and the TOML parses. Nothing committed or launched. All 13 code claims were re-read at `644c96f` and hold; no finding contradicted the spec, a Phase C ruling or LOCK-ORDER.

**Findings (12 BLOCKING + 1 SHOULD-FIX, none rejected):**
- **APPLIED** F1 — upgrade cases target-pinned, six new tables, raw-psycopg SQLSTATE [c1].
- **APPLIED** F2 — catalogue unique key: same-source duplicates refused, cross-source accepted, operator row intact [c2].
- **F3, split.** APPLIED: `candidate_id` is text (`other:<vote id>`, three forms — spec §7 PC5-3 forces it) [c3]. **NEEDS RULING** (OR-4 — the spec gives no order key for "latest vote"): (A) spec's columns, latest = greatest `(created_at, id)`, P2's default while open; (B) `vote_seq bigint NOT NULL`, `CHECK (>= 1)`, `UNIQUE (pick_id, vote_seq)` in 0086, allocated by C4 under the pick row lock — **recommend (B)**, cheap only before P2 commits.
- **APPLIED** F4 — three V1 lookups (comparison, render gate, claim) get a V1 workflow check, the only V1 code C1 edits; the member trigger refuses a mixed-workflow pair [c4].
- **APPLIED** F5 — register CD6–CD10: what each pin checks and who owns the rest [c5].
- **APPLIED** F6 — `save_bundle` inside a savepoint; `read` compares scope, record id, version and column hash [c6].
- **APPLIED** F7 — `current_cast_lock(season_id, planning_scope_id)`; memberships from `body.members` only; document must agree on seal, approval event and hash [c7].
- **APPLIED** F8 — all seven C-tail rows, real V1 approval in enforce mode, no partial registration — **it needs your authorization before launch (below)** [c8].
- **APPLIED** F9 — documented caller sequence (FK parents held or created first), checked against `pg_constraint` [c9].
- **APPLIED** F10 — library items get a synthetic demand id; a blocked forecast carries no `step04` [c10].
- **APPLIED** F11 — shortlist stores the ranked payload; `CastLockV3` structural only; twelve pick kinds through the typed builders [c11].
- **APPLIED** F12 — `C1_BASE` + `C1_SOURCE_BASE`; `git -C <repo-root> archive`; mutation checks in a detached worktree [c12].
- **APPLIED** F13 (SHOULD-FIX) — twelve rows pinned with exact keys; colon-free key parts [c13].

**Rule before launch:** `create_lock` takes the member prelock (`identity_lock.py:171-175`) before the later-episode locks (`:260-264`) — an LO-1 breach once P13 ranks `reference_versions`. Step 0 item 4 stops the build **before P1** while that is on the base. (A) a separately authorized V1-LOCKFIX-style round on `feat/b6-tabs` first (**recommended**, the critique's route); (B) a `DECISIONS.md` line making C1's P0.5 that package. With neither, the chain ends at Step 0 with no marker.

**Packages → C-T1:** P0.5 carry-over (or the ruled V1 correction); P1–P7 migrations 0085–0091, target-pinned — a, d; P6 also b, c; P8 `v3_cast` family + bump — f, h; P9 `CastV3Store` — g; P10 kinds + typed references — e, c; P11 lock builder/readers + the three V1 lookups — e, b, c, f; P12 row records vs DDL — a, d; P13 tracer C tail — no clause (C4–C9's base); P14 register, consolidated 0084→0091 upgrade, regeneration — a, d, f, h.

`c1-pipe.sh` stops at the first line by design (exit 4). Backups of the v0.1 inputs: `/tmp/claude-0/c1-revise/orig/`.

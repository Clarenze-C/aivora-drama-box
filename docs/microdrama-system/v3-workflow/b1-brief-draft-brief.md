# Draft the B1 build brief and chain file (doc job, no code)

Orchestrator: Opus, 23 Nov 2026. Phase A is complete. `feat/v3-integrate2` is at `aeea612` (A0–A6c, v3 cards, A6c fix, K4
lockfix). The launcher creates B1's worktree from the head of the main-branch merge (`feat/v3-m0m4`, Phase A plus T031 R5),
once that chain ships. Phase B is spec v0.7, ACCEPTED 23 Nov (`phase-b-v07-REPORT.md`). You write the two files B1's build
needs. **You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- `phase-B-spec.md` v0.7: the B1 package row in the §11 package table and every section it cites, B-T1/B-T2 (and any other
  B-T the row maps to B1), §2, §2.1, §2.4 (D1–D5 as now pinned), §13 data model rows for B-1..B-4, and §20 (finding map +
  "Deferred after the pilot").
- `phase-b-v07-REPORT.md` "Build readiness" in full: points (1)–(10) are binding on the brief.
- `B1-design-note.md` v0.4 (B1's design, critiqued to Codex r3, updated by v0.7). It is the B1 builder's main input.
- `LOCK-ORDER.md` v1.4.1 (the OB-2 §3 guard row; LO-1…LO-6).
- `DECISIONS.md` "Phase B: Opus review rulings (operator, 22 Nov)".
- Templates: `a6c-build-brief.md` (latest shape) and `chains/a6c.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b1-build-brief.md`, in the shape of `a6c-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/b1-records`, branch `feat/b1-records`, created by the launcher ("read HEAD with
     `git rev-parse HEAD` and record it as the base").
   - B1's design note already exists. The builder keeps `B1-design-note.md` current where the build pins something the note
     leaves open, and lists each such edit in the report. No separate critique step.
   - Packages P1..Pn, each with its tests named and one commit per package. Map every B-T case B1 owns to a package. Name
     the targeted tests per package; run the full suite ONCE, at the end.
   - **Migrations: B1 owns 0080–0083 only** (B-1..B-4). Re-audit the tail at the base first; if 0080 is taken, stop with
     NEEDS RULING.
   - Build readiness points (2) (`StoryV3Store` takes no advisory lock; the new tables registered in the lock tracer as
     L27-guarded), (7) (episode numbers ≥ 9000 refused), (8) (no-drift oracle = byte identity against `9757d42`, i.e.
     `git diff --exit-code 9757d42 -- <the three contract modules + regenerated artifacts>`) and (10) (re-verify code anchors
     at the base) as explicit steps. Points (1), (3)–(6) and (9) belong to B2–B5: list them in the brief under "Not in B1"
     so the builder doesn't start them.
   - Lock rows: if B1 needs a row v1.4.1 lacks, propose it in the report; don't edit `LOCK-ORDER.md`.
   - Report `b1-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not committed. Top line
     when done: `B1: ALL PACKAGES DONE`.
   - Tests, safety and scope rules as in `a6c-build-brief.md` (basetemp `/tmp/claude-0/b1-basetemp`; no `rm`; no stash; never
     print env or secrets; offline/mock only).
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b1.toml`, copied from `chains/a6c.toml` with
   `name = "dramabox-b1"`, `cwd = "/root/AIVORA/drama-box/.scratch/b1-records"`, the new `build_brief`,
   `out_dir = ".../v3-workflow/chains/b1"`, `safety_path = true`, `size = "L"`, no `review_not_before`, and basetemps renamed
   `b1-chain-verify-*`. Verify list, in this order:
   - the marker check `head -12 …/b1-build-REPORT.md | grep -q 'B1: ALL PACKAGES DONE'`;
   - `make lint`;
   - `make contracts-check`;
   - `tests/unit`;
   - `tests/integration/pipeline`;
   - `make v3-pilot` (offline env vars set);
   - `make pilot` (offline env vars set; the spec requires the V1 pilot green at every B gate);
   - and **last**, `tests/integration/v3 tests/contract` (the waiver scripts need it last).

Check: `python3 -c "import tomllib;tomllib.load(open('<b1.toml>','rb'))"` parses.

Final message: first line `B1 BRIEF: DONE` (or `B1 BRIEF: BLOCKED` plus why), then the package list with the B-T mapping
in under 20 lines.

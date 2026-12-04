# Draft the C3 design note, the C3 build brief and its chain file (doc job, no code)

Orchestrator: Opus, 4 Dec 2026 19:35Z, under the operator's full autonomy (operator away until ~06:00Z 5 Dec).
Phase C is spec v0.5 (`phase-C-spec.md`, 19 Nov; operator rulings in `DECISIONS.md` "Phase C").

C3 is Phase C's third package (spec §13): **the generation runtime.** It covers:
- lanes;
- `cast_v3.generate`: gen_seq, seed persistence per `<pick, gen_seq>`, the `GenerationAdapter` wrap;
- fake-first wiring, and the Nano Banana adapter with its live switch;
- the cross-system lock: fairness, inode pinning, and Drama-local recovery admission (PC-7, OC-C2);
- the GD5 provisional-price exception (OG-3, §2.2 CD10);
- metering, and the provenance write path.

Gates: **C-T5, C-T6, C-T14b.** §13 marks C3's note **"Critiqued first" (money, locks)**: one Codex critique of your
note and brief follows, then a revise step applies it before any code.

C3 builds on **C2** (`feat/c2-items`), which is still in its chain while you draft. Anchor every claim at the C2
worktree's current HEAD (`git -C /root/AIVORA/drama-box/.scratch/c2-items rev-parse HEAD`) and record that SHA in
the note. C3's real base is C2's final head; the builder re-verifies every anchor there at Step 0.

**You write no code, launch nothing and commit nothing.**

## Safety: binding on you, and written into the brief for the builder

- **Never open, create, lock or stat the real ARISA lock file** `/root/AIVORA/arisa/studio/sfw/vertex-generation.lock`
  or anything else under `/root/AIVORA/arisa/`. The one exception: you may READ `arisa/studio/sfw/recovery.py` (the
  flock pattern, spec §5).
  - ARISA's live SFW image jobs hold that lock. A test that takes it stalls a paid production run.
  - Every lock test uses a temp directory that stands in for the canonical parent (spec §5, OC-10). The brief says
    so in its own words.
  - The brief must also pin one test that fails if the lock path resolves outside the basetemp.
- **No live or paid call:**
  - no Nano Banana / Vertex / Botnoi / ElevenLabs request;
  - no credentials read and no env printed;
  - `nano_banana.enabled` defaults to false, and the fake provider stays the default composition.

## Read (by range; grep first)

- **`phase-C-spec.md` v0.5:**
  - the header change log; §1 (the binding lines that name C3, generation, lanes, admission, §1.7);
  - **§2.2 CD10** (GD5); §3's price and quote lines (`image_price`, GD5);
  - **§5 whole**; §9's provenance write path (what C3 writes vs what C9/C10 own);
  - **§10 and §10.1** (jobs, fence, waits, lock order);
  - §13 (the C3 row, "Routing", "Deferred after the pilot");
  - **C-T5, C-T6, C-T14b**; §15; the §16/§17/§18 rows citing C3, the lock or GD5.
- **`DECISIONS.md`:**
  - the "Phase C" operator rulings (19 Nov: OC-*, OC-C1..OC-C4, OG-3);
  - every entry from 28 Nov on, including **4 Dec 19:35Z** (C2's eight rulings: OR-C2-3's category, OR-C2-4's
    `cast_unit_prices`, OR-C2-8's expression slots are C3's inputs).
- **C2:**
  - `C2-design-note.md` §12 ("What C3 and C4 need from C2") and §15;
  - `c2-build-REPORT.md` "Hand-off seam points" (grep the heading) and its deviations;
  - `chains/c2/REVIEW.md`, and `FIX1_FINAL.md` / `CHECK.md` if present (mirror their findings as lessons).
- **C1:** `c1-build-brief.md` (template and lessons) and `C1-design-note.md` §11. For C1's records C3 writes to (the
  lanes and CHECK plumbing of migration C-8, `provenance_records`), cite the C1 note, then verify in the code.
- **`LOCK-ORDER.md`** (current version), plus the rows C1 and C2 proposed in their reports: every row a C3 write path
  takes.
- **The code at C2's HEAD, read only** (`/root/AIVORA/drama-box/.scratch/c2-items`). Grep for:
  - `S/contracts/providers.py` (`GenerationProvider`, the verified `:188–205` span);
  - the existing `GenerationAdapter` (`check_rights`, `build_image_request`), the fake generation provider, and
    `ProviderOperation` (`reconcile`, `NOT_FOUND`);
  - `provider_qualifications` (A6), the jobs runtime (DeferReason, `WAITING_PROVIDER`, `retry_after`, leases);
  - `reference_versions` `UNIQUE (season_id, cache_key)`;
  - the budget service's admission and reservation path (`step_04`, `SEASON_SETUP`), and C2's `cast_unit_prices`
    and `CAST_CANDIDATES_PER_ITEM`.
- **Templates:** `c2-build-brief.md` (section order, Step 0, P0.5, lessons, "What the next package needs"),
  `C2-design-note.md` (note shape), `chains/c2.toml`.

## Write

### 1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/C3-design-note.md` (v0.1, main checkout, not committed)

It pins, with file:line anchors verified at C2's HEAD:
- **`cast_v3.generate`:**
  - the job, its lanes (C-8's `image` / `media`), its input and its gen_seq allocation;
  - **seed persistence once per `<pick, gen_seq>`** (PC-15): where it lives, and which steps retain it (transport
    retry, poll, reconcile, restart) versus which allocate a new one (new candidate, re-roll);
  - the `cache_key` derivation, and the `UNIQUE (season_id, cache_key)` guard (never weakened).
- **The adapter wrap:** what it reuses unchanged (`check_rights`, `build_image_request`) and what it adds.
  - `NanoBananaProvider` against `GenerationProvider`.
  - The castkit/scenecraft builders (`S/cast_v3/promptkit.py`, the face-lock prompt of master §4.4.2).
  - The live switch: four pieces, any one missing keeps it disabled, and it is never zero-priced.
- **The cross-system lock:** `cross_process_generation_lock(path)`:
  - read-only open, `flock(LOCK_EX | LOCK_NB)`;
  - busy → `PROVIDER_LOCK_BUSY` with `retry_after`; missing or unreadable → `GATEWAY_UNAVAILABLE`;
  - `fstat` against the pinned inode → typed BLOCKED;
  - fairness bounds, and a hold span from submit through final poll;
  - the parent-directory topology as a qualification check.
- **Drama-local recovery admission (OC-C2):** its record (where, which columns or document), when it is published,
  and the check under flock before every submit.
  - What clears it: terminal completion or `NOT_FOUND`, proved by reconciliation.
  - What retains it: running or unknown outcomes, worker death, an ambiguous submit.
  - Re-publication before a resubmit.
  - C-T6's kill-after-publication-before-submit case.
- **GD5 (OG-3, CD10):** the provisional quote admits only the pilot's initial batch; re-roll and generate-next refuse
  typed. Name the quote's storage, its check, and the refusals.
- **Metering:** every dispatch is a `ProviderOperation` with a reservation (`step_04`, `SEASON_SETUP`, the category
  of OR-C2-3); receipts are measured only; admission follows phase-A §5.2 order; nothing paid runs before the setup
  approval (C-T14b).
- **The provenance write path** C3 owns, and what stays for C9/C10.
- **Migrations:** C1 delivered 0085–0091.
  - If C3 needs a record C1 did not deliver (for example the seed or the recovery admission), design it as the next
    migration number after the tail and mark it in the note.
  - The critique reviews it. Applied migration bytes are never edited.
  - Prefer an existing table where the spec allows one, and say why.
- **Error precedence** for every new reader, command and job outcome: one pinned order per entry point, each branch
  tested (C1's and C2's reviews were mostly about this).
- **Lock rows** each write path takes, in LOCK-ORDER order. A row LOCK-ORDER lacks is proposed in the report, not
  added to `LOCK-ORDER.md`.
- **What C4 needs from C3** (the dispatch C4's entry helper and re-roll call), and what C8/C9/C10 need.
- A `## Open rulings` heading for anything the spec leaves undecided: the options, your recommendation, and a
  **buildable default**. Do not decide design questions the spec leaves open.

### 2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c3-build-brief.md`, in the shape of `c2-build-brief.md`

- **Worktree:** `/root/AIVORA/drama-box/.scratch/c3-runtime`, branch `feat/c3-runtime`, created by the launcher from
  C2's final `feat/c2-items` head. The builder records `git rev-parse HEAD` as the base.
- **Step 0, before any code:**
  - re-verify every anchor in the brief and the note at the base, and record drift in the report;
  - check `DECISIONS.md` for rulings on the note's open questions;
  - a design change is `NEEDS RULING`: stop that package, and continue with packages that don't depend on it.
- **P0.5 — carry-over, one commit before P1:** any BLOCKING finding still open in `chains/c2/CHECK.md` when the build
  starts (the builder reads the file).
  - If none is open, P0.5 is empty. Say so in the report.
  - Otherwise fix each finding as C2's own code: one test red on the base, green after.
- **Packages P1..Pn,** one commit each. Map **every C-T5, C-T6 and C-T14b clause** to a package and a test. Name
  the targeted tests per package; run the full suite ONCE, at the end.
- **Lessons:** carry `c2-build-brief.md`'s list forward, and add the C2 review and check lessons. Add these:
  - **lock tests never touch a real path** (see Safety);
  - **multi-process tests have a deadline and clean up their children**;
  - **no test sleeps on wall-clock time where an injected clock works**.
- **Not in C2 or C3:**
  - C4–C11 scope: the entry helper and its job, votes, bulk acceptance, the re-roll and generate-next commands,
    staleness, wardrobe, voices, SFX/YuE2, the CAST LOCK gate and `cast_step04_blockers`, import_cast, output
    inspection's checks, the Tab 4 UI;
  - the ARISA-side protocol (deferred, OC-C2);
  - anything "Deferred after the pilot";
  - any live or paid call;
  - any change under `/root/AIVORA/arisa/`.
- **Report:** `c3-build-REPORT.md` in the main checkout's `v3-workflow/`, with "Resume here"; not committed. Top line
  when done: `C3: ALL PACKAGES DONE`.
- **Tests, safety, scope,** as in `c2-build-brief.md`, plus the Safety section above:
  - basetemp `/tmp/claude-0/c3-basetemp`;
  - no `rm`, no stash, no push; never print env or secrets;
  - offline/mock only; change only files under `microdrama/`.

### 3. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/c3.toml`, copied from `chains/c2.toml`

- `name = "dramabox-c3"`
- `cwd = "/root/AIVORA/drama-box/.scratch/c3-runtime"`
- `build_brief = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c3-build-brief.md"`
- `out_dir = ".../v3-workflow/chains/c3"`
- `safety_path = true`, `size = "L"`, `build_effort = "xhigh"`, `fix_effort = "xhigh"`
- `verify_timeout_s = 14400`, and no `review_not_before`
- basetemps renamed `c3-chain-verify-*`
- `scope = ["^microdrama/.*"]`
- the same verify list and order as c2, with the marker `C3: ALL PACKAGES DONE` in `c3-build-REPORT.md`.
  `tests/integration/v3 tests/contract` stays **last**.

Rewrite the header comment for C3. Check that it parses:
`python3 -c "import tomllib;tomllib.load(open('<c3.toml>','rb'))"`.

## Final message

First line `C3 BRIEF: DONE` or `C3 BRIEF: BLOCKED` + why. Then, in under 20 lines:
- the package list with the C-T5/C-T6/C-T14b mapping;
- any migration and why;
- the note's open rulings and the defaults you chose;
- the C2 SHA you anchored at.

C1 is built: all packages are committed on `feat/c1-records` (HEAD `877457f`, 16 commits from `f61ed42`), nothing is stopped and no ruling is open. The report `c1-build-REPORT.md` carries `C1: ALL PACKAGES DONE` on line 3. Nothing was pushed or merged.

## One line per package

- **P0.5 (1)** `71cc7e3` — B6's check carry-over and `prop_states` (card #571): four findings fixed red-then-green; the production worker's story lane left to phase G.
- **P0.5 (2)** `7d007c0` (= `C1_SOURCE_BASE`) — the V1 LO-1 correction: `create_lock` locks the episode set before the member prelock. The Step-0 check found the inversion on the base, verbatim in the report.
- **P1–P7** `98b17f0`, `918ea11`, `2728217`, `2628720`, `79d6551`, `66e1ba6`, `691ec42` — migrations 0085–0091 (six new tables, OR-4 built as ruled B). Each has a target-pinned upgrade case and raw-psycopg DDL cases; the V1 `LockView` is unchanged across 0090.
- **P8** `eb144dd` — the `v3_cast` contract family: 153 / 125 / 207. The V1/V2 and `v3`/`v3_story` families are byte-identical against `C1_BASE`.
- **P9** `b7a10e2` — `CastV3Store`: scope-owned, lock-free, the bundle in a savepoint.
- **P10** `5cc61f8` — the workflow-aware kinds and the typed reference builder/reader; the twelve kinds roundtrip with the §2.1 mapping's exact keys.
- **P11** `f888a80` — the lock builder, the lock readers and the version-tagged reader, plus the three V1 lookups: each refuses a V3 lock by name and keeps its V1 result.
- **P12** `341f333` — the row records' typed helpers and the DDL-agreement tests.
- **P13** `8e76a3b` — all seven C-tail rows in the tracer. The real two-episode approval is clean under enforce mode; reverting the P0.5 correction alone fails it with the tracer's own `LO-1` verdict.
- **P14** `877457f` — the crossing register (CD1–CD10), the consolidated 0084→0091 upgrade, the source pins, and one extra file (below).

## Final test counts

- **Tests added:** 144 test functions, none removed.
- **End-of-build sweep on `877457f`:** 59 batch runs, 58 green, **6,271 passed, 0 failed**.

  | Suite | Passed |
  |---|---|
  | `tests/unit` | 3,523 |
  | `tests/integration/v3` | 1,745 |
  | `tests/integration/pipeline` | 53 |
  | `tests/integration/persistence` | 214 |
  | `tests/contract` | 567 |
  | `tests/integration/validation`, `llm_gateway`, `scaffold`, `script_maker` | 70, 88, 3, 8 |

  The 59th run was a malformed line in my own batch file (pytest was handed a path it could not find, so no test ran); corrected and re-run green. One chain of the v3 suite (617 tests) ran on the P13 tree, before P14's three test files existed; those files are byte-identical at the final commit.
- **Gates:** `make lint` → `All checks passed!` / `844 files already formatted`; `make contracts-check` → `153 schemas, 125 valid and 207 invalid examples; OK`; the clean-checkout regeneration gives an empty `diff -r`.
- **Mutation checks:** every guard reverted alone in a detached scratch worktree.
  - P14's 20 and P6/P7's 15: all caught.
  - P13's 10 and P8–P12's 50: all caught.
  - 0085–0089's 141: 138 caught; the 3 survivors are `NOT NULL`s on `v3_cast_documents`' primary-key columns, which the key still enforces.

## What differs from the brief

- **P14 has a third file, `test_c1_ddl_guards.py`** (24 cases). Reverting every guard of 0085–0091 alone showed that no case asserted 45 of the new tables' 53 `NOT NULL` columns, one foreign key, each table's primary key as a key, or eight CHECK predicates. The file pins them from lists read from the DDL.
- **P13's commit also corrects one dead assertion in P9's store test.** The tracer names a caller by its short module name, so the `"cast_v3"` filter could never fire.
- **The sweep's first mutation pass counted four broken-SQL mutations as catches.** They were redone, and every red's reason is quoted in the report.

## Left to you

- The two post-pilot Mission Control cards (cross-phase #7) do not exist; nor does a card for the production worker's story lane. I filed nothing.
- Three LOCK-ORDER proposals, all documentation; they are listed in the report's lock-audit section.
- `make check`, V1 `make pilot` and `make v3-pilot` were not run by this build; that is the chain's verify.

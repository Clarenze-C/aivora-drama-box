`T031 FIX5C: DONE`. All five findings are addressed in one commit on `feat/t031-fix4`; the chain's verify step (`make check`) has not run yet, per the brief.

- **Base:** `215a3fefb80fad80153e7fd1ebb652b121a1c103`
- **Head:** `44b6f4bc5295bc7c131cc41d38a618c1ae62e340` (tree clean, only files under `microdrama/`)
- **Report:** `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5c-REPORT.md` (first line verified with the chain's own grep)

## What changed

| Finding | Fix |
|---|---|
| **F1** `janitor.py:743` | No behaviour change, as the ruling allows. Docstrings now say the allocation reads the pod's whole lease chain. |
| **F2** `janitor.py:744` | The scoped pass fails closed: billing is deferred unless this pass's scan proved the pod gone (`_scan_proves_gone` at `janitor.py:792`, deferral at `:1338-1355`). |
| **F3** `benchmark_service.py:1911` | `sweep()` runs one scoped pass per distinct `authorization_sha256` among the open and contradicted proven acquisitions (`benchmark_service.py:1889-1935`). One authorization is still one pass. |
| **F4** `janitor.py:1063` | The scoped leases' pod bindings are read before the scan (`janitor.py:836-853`). A pod bound after it is never declared absent (`:1126`) and its billing is deferred. |
| **F5** `janitor.py:907` | The tail records the clock after the terminate read-back (`janitor.py:739`); absence records the scan's own instant (`:878`, `:1147`). |

## Tests

Nine new tests in `microdrama/tests/unit/pipeline/test_t031_fix5c_scoped_pass_janitor.py` and `…_benchmark.py`; each red message is in the report.

- **Red on `215a3fe`:** 8 failed, 1 passed. The pass is F1 (see below).
- **Green on the fix:** 9 passed.
- **Targeted list** (fix5, fix5b, fix5c, janitor, billing and lease unit tests): 171 passed. The two new files were re-run after a final test-only edit to F3 and passed; the other files in that list were not.
- **Beyond the list:** I also ran the two integration files that drive the janitor's full sweep, because F5 touches the tail they share: 48 passed.

## Open questions

1. **F1 has no red.** The base already satisfies the ruling: allocations equal the full sweep's, re-ingesting adds nothing, and experiment 2's lease is untouched. The test is the proof, green on both.
2. **Full sweep on a failed list call.** It keeps the T045 rule (no deferral). The same fail-closed rule would apply there — card?
3. **F4 is the smallest diff.** The "direct lookup confirms it is gone" branch is not built; a pod bound after the scan waits for the next pass.
4. **F2 reading.** "Termination not confirmed" is read as "terminate owed and unverified" (terminal lease or interrupted shutdown). A healthy running lease's periodic billing pull is not deferred.
5. **F3.** A pass whose world cannot be composed still aborts the sweep, as before.

Logs and a base-source export (14 MB) are left in `/tmp/claude-0/t031-fix5c-logs/`; I did not delete them because the brief forbids `rm`.

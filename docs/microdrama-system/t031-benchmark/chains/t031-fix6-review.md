# Review: __NAME__ (scoped, money path)

A scoped GLM build ran on the T031 RunPod billing and termination path. The brief is `__BRIEF__`. It states three items,
F1–F3, and what "done" means for each. The diff is `__BASE__...__HEAD__`; it is read-only, and the working directory is
the build's worktree.

This is NOT a fresh review of the whole benchmark. Review ONLY:

1. Whether each of F1, F2 and F3 is done as the brief defines it, with its tests. The tests must be red on the base and
   green on the head.
2. Whether the diff itself introduces a defect on the money path:
   - a pod left running or terminated wrongly;
   - billing double-counted or dropped;
   - a hold released while spend is unverified;
   - another experiment's lifecycle state changed;
   - a refusal or audit weakened.

Specific traps to check:

- **F1** must not make a SUBMITTED operation resolvable while its source pod is still bound or live, nor when its
  termination is unverified.
- **F2**
  - must never ingest a bucket twice across re-ingest, the scoped pass and the full sweep;
  - must not rewrite `terminate_verified_at`;
  - must not ingest buckets of a different pod or account.
- **F3** must not change the behaviour of sweeps driven with a caller's world: resume's owed cleanup, reconcile's fenced
  recovery and `_finish_phase`. An idle or expired coordinator lease must still be cleaned up.

Verify evidence from the build (tail of the verify log):

```
__VERIFY__
```

fix5c's three known open findings (`chains/t031-fix5c/REVIEW.md`, card #518) are out of scope. Do not repeat them.
Anything else you notice outside F1–F3 and their diff becomes a card, not a finding.

Severity and scope tags:
- `[BLOCKING]` = the shipped code leaves a paid resource running or mis-billed, loses or double-counts money, or breaks a
  rule the brief states;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = style;
- `[prod]` = shipped code;
- `[test]` = tests and fixtures.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
```

or:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.

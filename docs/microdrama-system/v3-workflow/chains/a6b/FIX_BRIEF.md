# Fix round: dramabox-a6b (exactly one round)

A review of the build at HEAD 01050586d3 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1297 — A persisted pod ID bypasses ensure_pod, including verification and activation; recovery after binding but before verification can dispatch paid renders against an unverified CLAIMED lease.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1307 — Dispatch still recomputes attempts_used + 1; if a takeover commits attempt 1 between the pending scan and this read, the previous holder dispatches attempt 2 instead of reusing the original identity.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:377 — GPU, worker and LLM recovery adapters omit ownership guards; losing the singleton during recovery allows subsequent cleanup or reconciliation actions to start.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:242 — Phase guards leave billing-ingestion, unbound-hold and terminal-settlement loops without per-item checks; ownership lost during one item does not stop later items.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:469 — Recovery unconditionally marks returned summaries COMPLETED, including nonzero failures, and discards item errors; unfinished work loses its retry obligation and the tick can report SUCCEEDED.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:397 — _render_poll_sweep never populates report.actions["w05"]; every render-poll recovery raises KeyError after sweeping, leaving the intent retryable and repeatedly failing subsequent ticks.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/metrics.py:44 — Approval selection differs from A4’s authoritative reader: it orders by timestamps and removes superseded decisions before selecting. It can resurrect older approvals or select the wrong decision, corrupting SLO and buffer counts.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1514 — LLM outcomes VANISHED_UNKNOWN and UNREACHABLE are marked COMPLETED, while recognized terminal outcomes never enter tick errors; unresolved reconciliation can therefore produce successful health instead of the required failure classification.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:233 — Ownership is not checked after the final action; losing the lock during that action still closes SUCCEEDED and can overwrite the successor tick’s orphan-abort status.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1555 — Buffer measurement uses the execution date instead of the claimed summary date; Wednesday-before-09:00 catch-up emits Tuesday’s summary with Wednesday’s buffer boundary, changing counts and alerts contrary to the claimed-date contract.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6b-build-brief.md still governs: same file scope, same stated rules, same
  acceptance tests.
- One test per finding: a test that fails before your change and passes after it. Extend
  the suite the build already used; do not rewrite it.
- Tests: while fixing, run only the new tests and the tests of the files you change. Run the
  build's full suite ONCE, at the end; if something fails, re-run the failing tests, not the
  suite. The chain runs the full suite again after you finish.
- No refactors, no drive-by fixes, no new findings from you — those are cards for another
  day, and spending this round on them is how builds stall.
- Commit your work when done (the chain also WIP-commits anything you leave uncommitted,
  in scope, before the check).

Final message (your `--out` file): one line per finding above, each saying what you changed
to resolve it, in the same order. Nothing else.

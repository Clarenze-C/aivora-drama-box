**Verdict: FIX-REQUIRED.**

Reviewed only `b9137f8..f24de0a`. The merge base is `b9137f8`, so the requested three-dot scope matches.

| Item | Status | Reproduction and evidence |
|---|---|---|
| RR2-1 | **PARTIAL** | Original observer ordering preserves `SUCCEEDED`; early-timeout and registry-path variants still overwrite results. [ai_route.py:2371](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2371) |
| RR2-2 | **PARTIAL** | `Bash` init plus invalid cost, deadline, or cancellation now yields `ISOLATION_VIOLATION` with output discarded. A collected rogue call without init still escapes. [ai_route.py:2125](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2125) |
| RR2-3 | **PARTIAL** | Held-lock, slow-stdin, and prelaunch quota-crossing probes pass. Post-run expiry and publication remain defective. [ai_route.py:2535](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2535) |
| RR2-4 | **CLOSED** | Malformed line plus success terminal produces sticky `PARSE_ERROR`. [ai_route.py:1451](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:1451) |
| RR2-5 | **CLOSED** | Mocked planted-hard-link reproduction rejects before truncation; content survives. [ai_route.py:1516](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:1516) |
| RR2-6 | **PARTIAL** | Original absent-cache path change now refuses; present-cache metadata remains unbound, and “resolved” paths are literal strings. [ai_route.py:1792](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:1792) |
| RR2-7 | **CLOSED** | Production config/code contain no `quota_file` override; module injection receives the remaining timeout. [ai_route.py:1942](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:1942) |

- **RR3-1 — BLOCKING — Owner/registry write protection remains incomplete (RR2-1).**  
  [ai_route.py:2177](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2177) emits a prompt-timeout result before dedupe checks. The probe overwrote an owner’s `SUCCEEDED` with `DEADLINE`, without calling `strict_claim`. Separately, supplying the registry’s `1.json` as the observer output bypasses the owner-path comparison and overwrites completed registry state with `IN_PROGRESS`. **Fix:** protect owner and registry paths before every result write, including pre-claim timeout output.

- **RR3-2 — BLOCKING — Missing init suppresses positive isolation evidence (RR2-2).**  
  [ai_route.py:2129](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2129) returns before checking collected tool calls when a truncated stream has no init. A stream containing a `Bash` tool call followed by deadline/cancellation produced `DEADLINE`/`CANCELLED`, respectively. **Fix:** evaluate positive violation evidence independently; suppress only the missing-init assertion on truncated streams.

- **RR3-3 — BLOCKING — Post-run deadline crossing still returns success (RR2-3).**  
  [ai_route.py:2535](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2535) reads quota and finishes without rechecking expiry. An injected post-run read crossed a five-second deadline at six seconds, yet returned `SUCCEEDED`. Report judgement call 4 narrows binding ruling 3 without an operator exception. **Fix:** apply expiry enforcement to post-run reads and terminal selection, preserving isolation precedence.

- **RR3-4 — BLOCKING — Publication timeout loses the replay barrier (new in this diff).**  
  [ai_route.py:2344](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:2344) can raise after emitting success. With the publication lock held through expiry, the probe emitted `SUCCEEDED`, overwrote it with `DEADLINE`, then raised `StrictDeadlineReached`; no completed registry record was written. After the owner exits, the same paid attempt can execute again. **Fix:** preserve terminal state and a durable replay barrier across publication failure; do not re-enter terminal emission for a publication timeout.

- **RR3-5 — SHOULD-FIX — Policy identity binding remains conditional (RR2-6).**  
  [ai_route.py:1887](/root/.claude/.claude/worktrees/a0r1-airoute/scripts/ai_route.py:1887) hashes present-cache bytes while omitting its path and rules. Changing either path or resolution rule independently passed self-check with identical identity. Absent-cache paths also use `str(path)`; different actual resolutions retained identical identity. **Fix:** bind the actual resolved path and both rules for every remote source, whether present or absent.

Existing role configurations are identical. Existing launch, guard, preflight, status, wait, and watch functions are structurally unchanged; `main()` matches after removing strict-only dispatch. The shared quota reader adds an optional timeout while retaining its 15-second default. Snapshot baselines are unchanged; pure behavior fixtures passed.

Validation was read-only: in-memory probes, structural comparisons, and clean `git diff --check`. Filesystem-writing pytest was not rerun. Production quota readers, credentials, network access, and real process launches were blocked; no files changed.

Open items return to the orchestrator for a ruling.
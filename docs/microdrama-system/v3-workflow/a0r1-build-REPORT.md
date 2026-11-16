A0-R1 FIX4: ALL DONE

# A0-R1 build report — the isolated `dramabox-llm` ai-route role (claude-configs)

Builder: GLM (z.ai), 11 Nov 2026. Spec: `phase-A0-spec.md` **v0.4**, §3 only.
Worktree: `/root/.claude/.claude/worktrees/a0r1-airoute` (branch `worktree-a0r1-airoute`,
on top of `main` @ `02b361a`). Every commit is on top; nothing amended or rewritten;
nothing copied into the live `/root/.claude`.

## Status

| Pkg | Scope | Commit | Tests |
|-----|-------|--------|-------|
| baseline | R1d fixtures generated from **pristine main before any change** | `9776fb3` | generator determinism verified |
| R1a | §3.1 role + §3.2 strict profile (argv, fixed env, cwd rules, session, SIGTERM, deadline, budget boundary) | `a6cf997` | 15 passed |
| R1b | §3.3 self-check (qualified version, PTY help, policy inventory, builtin inventory, policy identity) | `b0ce72e` | 25 passed (suite total 40) |
| R1c | §3.4 admission + §3.5 dedupe / result-3 / runtime isolation assertion / raw stream | `646e42e` | 18 passed (suite total 58) |
| R1d | regression snapshots, caller rule global, --list/--status/--quota helpers | `02af779` | 4 passed (suite total 62) |
| fix1 | Codex RR-1..RR-15 + one test-rig race fix (found by the full-suite run) | `ffb3810`, `b9137f8` | 107 passed (full suite) |

Full-suite summary line (final): `62 passed in 144.89s` under
`systemd-run --scope -p CPUQuota=45%` with `--basetemp=/tmp/a0r1-basetemp`.

## Red → green record (pytest summary lines)

- R1a red (before any implementation): `15 errors in 1.54s` (`KeyError: 'dramabox_llm'`),
  then `15 errors` (fixture), then during bring-up `11 failed, 4 passed` →
  `8 failed, 7 passed` → `1 failed, 14 passed` → **`15 passed in 20.79s`** (commit a6cf997).
- R1b: the §3.3 wiring necessarily landed *with* R1a's re-greening (R1a's suite runs the
  strict path, which the self-check gates — deferring it would have left R1a red). The new
  R1b tests were written after and driven to green: `19 failed, 6 passed` (test bugs:
  unwritten restore, non-hex UUID suffixes, empty-dict hooks data) →
  `6 failed, 19 passed` → `3 failed, 22 passed` → **`25 passed`**; suite `40 passed in 63.53s`.
- R1c red: `18 failed in 13.19s` (non-hex/short UUID suffixes in the test rig, call-count
  semantics, sync-job test design) → `2 failed, 16 passed` → **`18 passed in 59.27s`**; suite
  `58 passed in 144.11s`.
- R1d red: `2 failed, 2 passed` (fixture normalization: sibling out-dir, tuple↔list JSON) →
  **`4 passed in 3.26s`**; total `62 passed in 144.89s`.

## The argv/environment snapshot diff (A0-13): EMPTY

`fixtures/argv_env_snapshot.json` was generated from pristine main (`02b361a`) **before any
code change** (commit `9776fb3`), under a fixed parent environment with provider-var canaries.
`test_existing_roles_argv_and_env_are_identical` rebuilds the full matrix (7 roles × up to 5
variants: headless/effort/worktree/no-steps/interactive for plan; headless variants for zai
roles; prompt/scope variants for codex) after the change and asserts equality — the diff is
empty by assertion (`assert not diff`). A second fixture (`behavior_snapshot.json`, frozen
clock) pins `opus_pace`, `pick_orchestrator`, `preflight` outputs and the pre-existing
`--list` lines: all identical.

Pre-existing script suites (`test_guards.py`, `test_observability.py`) are
environment-sensitive from this GLM session and under the 45% CPU quota: both were run
against **pristine main in a detached worktree under identical conditions and failed there
too** (different, timing-shaped failures per run: a stub timeout in the race section; a
live-file glob/unlink race; `Pro login, provider env stripped` leaks the session's
`ANTHROPIC_AUTH_TOKEN` — their own docstrings require a plain/Opus shell). This is recorded
as pre-existing flakiness, not regression; the deterministic fixtures above are the R1d
gate. `test_goldfish.py`: **ALL PASS** after all changes.

## Policy-source inventory (R1b) — from the official docs

Linux, pinned CLI **2.1.322**. Source: the official managed-settings documentation
(https://code.claude.com/docs/en/managed-settings, page dated 2026-11-03) and
https://code.claude.com/docs/en/managed-mcp. Recorded in `models.json: dramabox_llm.policy_sources`:

| # | Source | Linux location | Precedence | Status |
|---|--------|----------------|------------|--------|
| 1 | server-managed (remote) settings | fetched at startup from claude.ai or a gateway; local cache replaces on each successful fetch | 1 (highest) | **UNCONFIRMED** — the docs confirm the mechanism but document **no local cache path** ai-route can read offline |
| 2 | managed settings file | `/etc/claude-code/managed-settings.json` | 3 (file tier; read at startup, reloaded on change) | CONFIRMED |
| 3 | managed settings drop-ins | `/etc/claude-code/managed-settings.d/*.json` (non-hidden, alphabetical, merged after the main file) | 3 (file tier) | CONFIRMED |
| 4 | managed MCP policy file | `/etc/claude-code/managed-mcp.json` (standalone `{"mcpServers": …}}`, exclusive control, not server-managed-deliverable) | file tier (MCP policy) | CONFIRMED |
| 5 | policy helper | the `policyHelper` key inside any present file-tier source; an executable whose emitted `managedSettings` replaces the selected policy | replaces the selected source | CONFIRMED (always refused by the self-check) |

Non-Linux sources excluded and recorded in `policy_non_linux_sources`: macOS MDM plist
(`com.anthropic.claudecode`), Windows HKLM and HKCU registry values. The docs' full order is
remote → MDM → files → HKCU; on Linux only 1 and the file tier exist.

**Fail-closed consequences in production today** (all deliberate, until the operator confirms
at §7): the UNCONFIRMED remote-settings entry and the `builtin_extensions["2.1.322"]` entry
(UNCONFIRMED: the docs say `--safe-mode` keeps "built-in tools/plugins" but document no
enumeration of them) each make the self-check return `ISOLATION_UNAVAILABLE`;
`expected_policy_identity` is `null` (not yet qualified) for the same reason. A builder-level
smoke run against the **real** pinned CLI (local `--version` and PTY `--help` only — no model
call; tests never touch the real CLI) confirmed: version check passes (`2.1.322`), the
complete-help check passes against the real 22,663-byte help (strict flags at bytes 8662–18593
and the tail marker at 22114, all beyond the ~8 KB piped truncation), and the run then refuses
on the UNCONFIRMED inventory, reporting the computed identity (`b8859139b2ea21c7…`) for the
qualification workflow.

## What was built (per package)

- **R1a** — `dramabox-llm` role (provider claude-pro, `isolation: strict`, model allowlist
  {sonnet, opus}, `--max-budget-microusd` default 1,000,000 / max 3,000,000, admission block)
  and the `dramabox_llm` config block in models.json. `run_strict()`: exact strict argv
  (`-p --safe-mode --tools "" --strict-mcp-config --no-session-persistence --permission-prompts
  none --output-format stream-json --verbose --max-budget-usd <converted> [--json-schema
  <exact bytes>]`), the fixed child environment (PATH derived from the pinned CLI dir, HOME,
  LANG, TZ, TERM, OTEL — nothing inherited, proven with parent canary secrets), absolute
  pinned executable, empty-cwd refusal with the A0S-3 hash-bound qualification-fixture
  exception, a new session (`start_new_session`), SIGTERM → group signal + `CANCELLED`
  (armed for the whole run, including during the self-check), internal `--deadline-s` →
  `DEADLINE`, micro→USD conversion by integer arithmetic at the CLI boundary only
  (1000000→"1", 1500000→"1.5", 2999999→"2.999999"), result/3 writer with the §3.5 write
  order, stream parsing and the raw stream at `<result>.raw.jsonl` (0600).
- **R1b** — the §3.3 self-check (all refusals `ISOLATION_UNAVAILABLE`, `launched=false`,
  exit 2): qualified-CLI version; PTY help capture with completeness = every strict flag +
  the version-pinned tail marker (`update|upgrade`); the policy inventory read per entry with
  refusals for unlisted `managed*` sources in the policy dir, unreadable/malformed sources,
  remote configured but unresolved, an executable `policyHelper`, and any source setting
  `hooks`/`enabledPlugins`/`managedMcpServers`/`mcpServers`/`env`/`permissions` (empty values
  count as setting nothing); the built-in executable-extension inventory; the SHA-256 policy
  identity over CLI version + per-source hashes + strict-profile version + the fixed env,
  compared against the qualification-recorded identity (null → unqualified), always reported
  for the qualification workflow.
- **R1c** — §3.4 admission in integer basis points (`QUOTA_UNREADABLE` +10 min;
  `QUOTA_5H` at the 5h reset at ≥ `max_5h_bp`; `PACE_WEEK` at the week reset when per-day
  bp falls under the minimum; `CONCURRENCY` +5 min over live claude-pro jobs) — exit 75,
  `launched=false`, REFUSED only for these; §3.5 dedupe by `(invocation_id, attempt)` under
  the registry lock (completed → stored-result replay incl. to a different result path with a
  journal `replay` line; live duplicate → CONCURRENCY; stale marker with a dead pid reclaimed;
  every terminal outcome stored); the runtime isolation assertion (exactly one valid init with
  explicit inventories, `effective_tools ⊆ {StructuredOutput}`, empty `mcp_servers`,
  StructuredOutput-only `tool_calls`; violation discards the output, keeps evidence + raw
  stream, records `violation_reason`, exit 1); `quota_before`/`quota_after` integer snapshots
  on every run.
- **R1d** — the fixtures/tests above; the Pro caller restriction verified global (GLM-caller
  env refused for `plan` and `dramabox-llm`); `--list`/`--status` run clean.

## Acceptance mapping (ai-route part)

- **A0-2** ✔ `test_strict_argv_exactly` (exact argv, `--tools ""`, no `--mcp-config`,
  `--bare` absent, no progress tool/paragraph/session-id), `test_empty_cwd_required`,
  `test_dotfiles_count_as_contents`, `test_qual_fixture_hash_bound`,
  `test_qual_fixture_requires_allowlist`.
- **A0-3** ✔ `test_fixed_environment` (child env == fixed set with parent canary secrets;
  `PATH` includes the pinned dir but the executable is the absolute pinned path),
  `test_new_session`.
- **A0-5 (ai-route part)** ✔ `test_unqualified_version`, `test_missing_version_output`,
  `test_help_missing_strict_flag`, `test_help_missing_final_section`,
  `test_pty_help_is_complete`, `test_unconfirmed_entry_fails_closed`,
  `test_unlisted_source_exists`, `test_forbidden_policy_keys`,
  `test_managed_mcp_servers_refused`, `test_dropin_forbidden_key_refused`,
  `test_malformed_managed_settings_refused`, `test_policy_helper_refused`,
  `test_remote_unresolved_refused`, `test_builtin_*`, `test_identity_*`; violation half in
  R1c's `test_isolation_violation` (extra tool, MCP server, non-StructuredOutput call, no
  init, malformed init).
- **A0-6 (ai-route part)** ✔ `test_quota_unreadable_refused`,
  `test_quota_unreadable_allowed_when_configured`, `test_5h_cap_refused_at_boundary`
  (retry_at = the 5h reset), `test_week_pace_refused` (retry_at = the week reset),
  `test_concurrent_strict_job_refuses_second`, `test_running_duplicate_attempt_refused_then_replays`,
  `test_5h_just_under_passes_fractional` (69.96% → 6996 bp). (The `defer` refund half is
  drama-box's package.)
- **A0-7 (ai-route part)** ✔ `test_completed_attempt_replays_without_running`,
  `test_next_attempt_runs`, `test_refused_attempt_stored_and_replayed`. (Concurrent-POST
  dedupe and tombstones are the gateway's.)
- **A0-13 (ai-route part)** ✔ snapshot diff empty (above); caller rule global; helpers
  unchanged.

## Injection seams (never weakened checks)

- **Pinned CLI path**: `dramabox_llm.claude_path` in models.json — tests pin the shim;
  production pins `/root/.local/share/claude/versions/2.1.322`.
- **Quota**: `AI_ROUTE_TEST_QUOTA_FILE` (windows-shape JSON) read instead of the endpoint;
  the gateway unit's fixed environment never sets it, and production reads the real OAuth
  windows exactly as before.
- **Caller detection**: unchanged `caller()`; tests control the environment (the existing
  pattern), and the restriction is asserted still-global for both roles.
- **Subprocess execution**: the shim is pinned via models.json; no PATH search.
- Credentials: synthetic `.credentials.json` in a temp HOME; the real one never opened.

## Judgement calls (all recorded with reasons)

1. **Order inside the strict run**: dedupe → cwd → self-check → admission → launch. Rationale:
   a completed attempt is history and must replay regardless of current isolation/quota; the
   cwd and self-check refusals are configuration truths that outweigh quota arithmetic.
2. **`concurrent_jobs`**: recorded as the integer count of *other* live claude-pro jobs at
   admission. Spec §3.5 says "(integer ms)", which reads like a parenthetical grouping with
   the quota fields' ms resets; a count is the only integer that fits the field's name. The
   drama-box side can remap if the spec owner meant an observation timestamp.
3. **Exit-code map**: SUCCEEDED/CANCELLED → 0, REFUSED → 75 (spec), ISOLATION_UNAVAILABLE → 2
   (config class), CLI_ERROR/PARSE_ERROR/DEADLINE/CAP_EXCEEDED/ISOLATION_VIOLATION → 1. The
   gateway classifies by the result file's `outcome`, so this map is diagnostic only.
4. **ISOLATION_VIOLATION vs CLI_ERROR**: the runtime assertion runs only on exit-0 streams;
   a non-zero exit keeps CLI_ERROR/CAP_EXCEEDED (nothing was produced to assert over). A0S-4's
   "missing/malformed init" case is covered for successful-looking streams.
5. **`violation_reason`**: added as one extra string field in result/3 (spec's field list is
   the gateway contract; an additive nullable string keeps it parseable) so gateway health can
   name the violation. `refusal_reason` stays admission-only (A0R-4).
6. **Concurrency counts all live claude-pro jobs** (plan included): the Pro window is shared
   and scarce, and the existing `claim()` already blocks plan behind a dramabox live file, so
   the block is mutual. The dramabox admission block is otherwise exactly §3.4.
7. **Forbidden policy keys with empty values** (`"hooks": {}`) count as setting nothing.
8. **Stale running markers** (dead pid) are reclaimed rather than refused — the gateway's
   recovery marks such attempts UNKNOWN and never relaunches them, so a re-invocation is an
   operator action.
9. **`cmd_list`** now prints `(--model)` for allowlist roles instead of the misleading
   `(codex config.toml)`; pre-existing lines byte-identical (asserted by fixture).
10. **OTEL in the fixed env** carries the role's canonical strict cwd so qualification and
    production hand the CLI identical bytes (the identity hashes the env).
11. **Tests-first deviation (R1b)**: the §3.3 wiring landed together with R1a's re-greening
    because R1a's suite exercises the strict path the self-check gates; R1b's own tests then
    drove the refusal matrix to green. Recorded here rather than hidden.

## Anything stopped at red

Nothing. All four packages are green (`62 passed` total). The production role is
deliberately **fail-closed** until the §7 qualification (UNCONFIRMED inventory entries +
unset `expected_policy_identity`).

## Resume here

R1a–R1d and Codex fix round 1 (RR-1..RR-15) are done and green (`ffb3810` + `b9137f8`,
107 passed). Everything meaningful is committed on `worktree-a0r1-airoute`; the only
uncommitted worktree files are `scripts/tests/ai_route/test_zz_dbg.py` (a comment-only
debug scratch, collects nothing) and `__pycache__` directories. Next: the orchestrator's
re-review of the fix round, then the §7 live qualification to confirm the remote-settings
cache rule and the built-in extension inventory, set `expected_policy_identity`, and
record the fixture hash.

---

## Fix round 1 (Codex review RR-1..RR-15)

Builder: GLM (z.ai), 12 Nov 2026. Input: `codex-review-a0r1.md` (FIX-REQUIRED). All fifteen
findings accepted and fixed; every "Fix" ruling applied as written. Branch
`worktree-a0r1-airoute`, commits on top of `02af779`: **`ffb3810`** (all fifteen fixes +
the 44-test suite) and **`b9137f8`** (one test-rig race in that suite, found by the
full-suite verification run; production code untouched — see judgement call 13).

### Red → green (tests first)

The fix-round suite `scripts/tests/ai_route/test_dramabox_fix1.py` (44 items) was written
first and run against **pristine `02af779`** (script and shim restored byte-exact via
`git show 02af779:…` into the worktree before the run):

- **Red on 02af779: `42 failed, 2 passed in 71.57s`** — every RR group has red tests.
  The two greens are deliberate: `test_rr7_structured_output_from_terminal_without_tool_event`
  (old code accepted the StructuredOutput tool-call input, so that one case happened to
  pass; the RR-7 red is its sibling `…_tool_input_not_accepted_without_terminal_field`)
  and `test_rr15_cwd_symlink_refused` (old code also refused, but via the policy-identity
  change rather than the symlink; the RR-15 reds are its two siblings).
- Green after the fix: see the per-RR table below.

### Per-RR record (all one commit; red lines from the 02af779 run above)

| RR | What was fixed (test → behaviour) | red → green |
|----|-----------------------------------|-------------|
| RR-1 | `strict_claim`/`strict_publish`: one protocol under the registry flock; the running marker carries an owner token; only the owner publishes or clears it. A duplicate observing a live owner answers non-terminal `IN_PROGRESS` (exit 75, `retry_at_ms`, `launched=true`) and writes only its own `--result-json` — never the owner's registry files or result path. | `test_rr1_duplicate_observer_never_touches_owner_state` red (duplicate wrote REFUSED into the owner's canonical result + unlinked the marker) → green |
| RR-2 | `strict_claim` rechecks the completed result AND the live marker inside the same lock that claims ownership (a preflight overlap can no longer re-execute a just-finished attempt); completion publishes under that lock; stale markers (dead pid) are reclaimed with a fresh token. | 3 × `test_rr2_claim_*` red (`strict_claim` did not exist; `strict_register` checked only `.running`) → green |
| RR-3 | The runtime isolation assertion now runs on the collected evidence BEFORE and independently of the exit status: a stream exposing Bash/an MCP server/missing init followed by exit 1 is `ISOLATION_VIOLATION` with the output discarded and the raw stream kept. (Build judgement call 4 is withdrawn.) | `test_rr3_violation_evidence_wins_over_exit_status`, `test_rr3_missing_init_with_error_exit_is_violation` red (CLI_ERROR) → green |
| RR-4 | Success requires exit 0 AND a terminal event with `is_error=false` AND `subtype=success`; subtypes map explicitly (`error_max_budget_usd` → CAP_EXCEEDED, everything else → CLI_ERROR) on both the exit-status and terminal-event branches. | `test_rr4_error_terminal_event_is_not_success`, `test_rr4_success_requires_success_subtype` red (SUCCEEDED) → green |
| RR-5 | One monotonic deadline from process start: select-bounded PTY help capture (cancel-aware), select-bounded prompt write, select-bounded stream read, bounded `wait(timeout=remaining)` for a child that closed stdout, final drain bounded by the same deadline, TERM → KILL after 10 s, and a terminal `DEADLINE` result whenever the deadline fires in any phase. | `test_rr5_child_closing_stdout_cannot_outlive_the_deadline`, `…_help_capture_is_deadline_bounded`, `…_prompt_write_is_deadline_bounded` red (unbounded hangs → test timeouts) → green |
| RR-6 | Policy keys are checked against a per-tier allowlist: `POLICY_INERT_KEYS` for settings sources, `POLICY_MCP_KEYS` for the managed-mcp file; every executable setting (`apiKeyHelper`, `awsCredentialExport`, `awsAuthRefresh`, `otelHeadersHelper`, `statusLine`, `fileSuggestion`, `policyHelper`, hooks of any kind) refuses, and any unknown key refuses. Pinned-version tests parametrize all of them. | 9 × `test_rr6_executable_and_unknown_policy_keys_refused[...]` red (5 helper keys + the unknown key passed) → green; `test_rr6_inert_keys_still_pass` guards the allowlist |
| RR-7 | The structured output is the terminal result event's `structured_output` field (validated to be an object/array); a `StructuredOutput` tool call alone no longer satisfies a schema (PARSE_ERROR when the terminal field is absent). The shim follows the documented contract. | `test_rr7_tool_input_not_accepted_without_terminal_field` red (SUCCEEDED from tool input) → green; the positive case is covered by its sibling |
| RR-8 | The parser boundary catches every decoding/conversion failure (non-object `message`, invalid cost, bad usage numbers) into a durable `PARSE_ERROR` result with the raw stream kept. A malformed event is a parse failure, not a silently skipped one — it cannot hide tool evidence. | `test_rr8_bad_message_field_is_durable_parse_error`, `test_rr8_invalid_cost_is_durable_parse_error` red (tracebacks, no result file) → green |
| RR-9 | Remote policy counts as absent only when positively established: a null path always refuses (CONFIRMED status alone unlocks nothing); a known cache path refuses unless the §7-confirmed `absence_rule` is recorded; the rule (and the cache bytes, when present) bind into the policy identity. | `test_rr9_confirmed_status_alone_does_not_unlock_null_path`, `…_missing_cache_without_established_rule_refuses`, `…_established_rule_missing_cache_passes_and_binds_identity` red → green |
| RR-10 | `AI_ROUTE_TEST_QUOTA_FILE` removed from the production path entirely. The offline seam is `dramabox_llm.quota_file` in models.json (a config seam like `claude_path`, set only in a test HOME, `null` in production, never inheritable through the environment). | `test_rr10_env_quota_file_is_ignored`, `…_no_env_seam_left_in_the_script`, `…_production_models_json_has_no_quota_file` red → green |
| RR-11 | An unreadable quota window (when allowed) skips only the quota-dependent comparisons; `max_concurrent` is still enforced — counted race-free from live attempt markers under the claim lock plus live claude-pro plan jobs. | `test_rr11_concurrency_enforced_when_quota_unreadable_allowed` red (launched a second job) → green |
| RR-12 | The snapshot matrix now drives `main()` itself through entry-point shims (Popen/execvpe/chdir/quota/live-jobs, clock and environment patches scoped and restored), capturing the FINAL launch argv, environment, cwd and stdin per role/variant: the headless `-p`, the `--session-id` argument, the progress paragraph on stdin, goldfish's prompt_template preparation (with the plugin gate), and the `--quota`/`--status` entry points. `behavior_matrix.load()` no longer leaves the global clock frozen (the freeze is scoped inside `matrix()`). Baselines regenerated from pristine main `02b361a` via `git show` extraction (see the proof below). The old `"brief" in vname` prompt-selection bug (all five plan variants recorded `headless=false`, no `-p`) is gone. | `test_rr12_fixture_captures_headless_prompt_session_and_paragraph` red (fixture had no `-p`/session/paragraph) → green; `test_rr12_behavior_matrix_clock_patch_is_scoped` red → green |
| RR-13 | Result-tier writes go through `_validated_dir` (real dir via `O_DIRECTORY|O_NOFOLLOW`, owned by the user, not group/world-writable) and `_open_exclusive` (`O_CREAT|O_EXCL|O_NOFOLLOW` 0600; an existing file is accepted only as a regular file with `nlink==1`, re-chmod through the descriptor). Applied to the result tmp, the raw stream and the strict stderr log. A planted symlink raises instead of being followed. | `test_rr13_result_tmp_symlink_is_not_followed`, `…_raw_stream_symlink_is_not_followed`, `…_world_writable_result_directory_refused` red (canary truncated / launch proceeded) → green |
| RR-14 | Qualification is a separate launch mode: `--qualification <record-id>` must match `qual_fixture.record_id` recorded in models.json, and only inside that mode does `--allow-qual-fixture` do anything. The production profile rejects `--allow-qual-fixture` outright (usage error, exit 2), even with the fixture configured and its hash matching. | 4 × `test_rr14_*` red → green; plus `test_qual_fixture_rejected_outside_qualification_mode` in the r1a suite |
| RR-15 | `--result-json` (and its `.tmp`/`.raw.jsonl` siblings) may not live inside the execution cwd — checked before anything is created there, so a nested path can never manufacture cwd contents. The execution cwd is validated for type/ownership (no symlinked final component, owned, not group-writable) and its emptiness (production) or contents hash (qualification fixture) is rechecked immediately before the spawn, after the self-check and quota reads. | `test_rr15_result_json_inside_execution_cwd_refused`, `…_cwd_symlink_refused`, `…_emptiness_rechecked_immediately_before_spawn` red → green |

### The regenerated snapshot proof (RR-12)

Both fixtures were regenerated from **pristine `main` @ `02b361a`** — never from the
modified code — by extracting the exact blobs and driving the fixed generators against
them (provenance is recorded in the fixtures' `_meta.repo` / `repo` fields):

```
mkdir -p /tmp/a0r1-pristine/scripts
git show main:scripts/ai_route.py > /tmp/a0r1-pristine/scripts/ai_route.py   # main = 02b361a
git show main:models.json       > /tmp/a0r1-pristine/models.json
python3 scripts/tests/ai_route/snap_matrix.py    --generate --repo /tmp/a0r1-pristine
python3 scripts/tests/ai_route/behavior_matrix.py --generate --repo /tmp/a0r1-pristine
```

`fixtures/argv_env_snapshot.json` now records, per role and variant, the final launch
(`cmd`, `env`, `cwd`, `stdin`) that `main()` actually executes — 21 variants across the
7 pre-existing roles plus the `--quota`/`--status` helper output. The committed fixture
provably contains what the old one omitted: the plan `headless*` variants carry `-p` and
`--session-id`, the stdin carries the progress paragraph, goldfish carries its prepared
prompt, and the helpers section is non-empty. `test_existing_roles_argv_and_env_are_identical`
rebuilds the matrix from the CURRENT checkout and demands byte-equality with that pristine
baseline: the diff is empty by assertion.

### Verification: the full suite and the three existing scripts

All runs under `systemd-run --scope -p CPUQuota=45% --quiet`,
`--basetemp=/tmp/a0r1-fix1-basetemp`, from this GLM session.

- **Full pytest suite** (r1a + r1b + r1c + fix1 + r1d, 107 items): the first run at
  `ffb3810` gave **`1 failed, 106 passed in 303.27s`** — `test_rr11_concurrency_enforced_…`
  lost a rig race (judgement call 13). After `b9137f8` (rig fix only):
  **`107 passed in 306.63s`**.
- **`test_guards.py`** (as a script): exit 1. `FAIL plan: Pro login, provider env stripped`
  (the documented GLM-session environment sensitivity — the session's provider env leaks
  into a check whose own docstring requires a plain/Opus shell), and the run then aborted
  with an uncaught 30 s `TimeoutExpired` in the timing-sensitive race section.
  **Pristine `main` @ `02b361a`, same conditions, same hour: also exit 1** with the same
  `Pro login, provider env stripped` failure (its run passed the race section this time —
  that class varies per run, as recorded at R1d). No new deterministic failure.
- **`test_goldfish.py`**: **ALL PASS** (exit 0), unchanged.
- **`test_observability.py`**: 21 PASS / **7 FAIL** at HEAD. **Pristine `main` @ `02b361a`
  under identical conditions: 21 PASS / the same 7 FAIL — the identical failure list**
  (all seven are the sleep-window status checks: `build: status shows background wait`,
  `…model wait after note`, `…counts tool calls`, `…step and usage`, `--json has step…`,
  `review: status shows the running command`, `review: status shows codex's message`).
  Every deterministic contract check (exit codes, runs.jsonl, argv/stdin bytes, watch
  content, quota exit 75) passes on both. The brief's "3 on main" baseline was not
  reproducible under this session's load — the failure count varies with machine
  contention; exact parity with main is the evidence recorded here. The diff introduces
  no new observability failure.

### Judgement calls (fix round 1)

1. **`IN_PROGRESS` semantics.** Non-terminal per the ruling: exit 75 with `retry_at_ms`,
   `launched=true` (the attempt HAS launched — its owner is executing; the old duplicate
   path could answer `launched=false` for a running call), `refusal_reason=null` (REFUSED
   stays admission-only, A0R-4). IN_PROGRESS is never written to the registry; the
   observer writes only its own `--result-json`. If the observer shares the owner's result
   path, the owner's later terminal write wins — the gateway classifies by outcome and
   keeps polling until terminal.
2. **Parse-crash vs violation precedence.** A decoding/conversion failure (RR-8) yields
   PARSE_ERROR before the isolation assertion runs: a crashed parse cannot be trusted to
   have collected complete evidence, and a malformed event must not be able to hide tool
   use behind a crash. A well-parsed stream always runs the isolation assertion first
   (RR-3), whatever the exit status.
3. **Shim `cli_error`/`cap` modes now emit a valid init first** (an isolated CLI that
   fails after initialisation). A no-init stream with a non-zero exit is ISOLATION_VIOLATION
   under the new precedence — that is exactly RR-3's ruling, and `no_init_exit1` covers it.
4. **The quota seam is a models.json key** (`dramabox_llm.quota_file`), not a CLI flag or
   module monkeypatch: the rigs invoke the real entry point as a subprocess, so neither
   monkeypatching nor a hidden argv flag fits; models.json is operator-trust config (the
   same tier that pins `claude_path`), cannot be injected through the environment, and
   production leaves it `null`. This satisfies RR-10's "module seam or test-only entry
   point, never an environment variable that production honours".
5. **The inert-key allowlist is minimal** (`cleanupPeriodDays`, `model`) and lives in the
   code with a comment pointing at qualification for extensions. Supersedes build judgement
   call 7: an unsafe key with an empty value now refuses too (a `{"hooks": {}}` document
   is a configured hooks setting, not "nothing").
6. **Cap mapping is literal** (`error_max_budget_usd` → CAP_EXCEEDED): other `error_max_*`
   subtypes map to CLI_ERROR per the ruling's explicit list; a future documented cap
   subtype is a one-line allowlist change at requalification.
7. **Concurrency counts claimed-but-not-yet-spawned strict markers** (under the claim
   lock), plus live claude-pro plan jobs. A refusal in preflight therefore holds the
   counter for the seconds its quota read takes — a slight over-refusal the retry_at
   (+5 min) absorbs; strict-vs-strict double launch is now impossible (the old
   live-file-only count had that race).
8. **RR-13 on `EEXIST`**: the `<path>.tmp` fallback accepts only a regular file with
   `nlink == 1` (a planted hardlink refuses); a planted symlink errors loudly. When the
   result cannot be written safely there is no result file at all — the gateway sees no
   result (UNKNOWN → operator) rather than a silently truncated file elsewhere. The
   marker stays behind for dead-pid reclaim.
9. **The matrix records only invocations `main()` accepts** (the old generator snapshot
   `build_*` output for argv `main()` itself refuses, e.g. `critique` with no prompt).
   `fast` variants carry `--allow-metered`; codex `review` gains a `review_prompt`
   variant (the instructions path that appends the diff scope to the prompt).
10. **Host-side note:** the first matrix generation run executed goldfish's default
    `--cwd /srv/some/repo` artifact mkdir before that variant was switched to the default
    artifacts path — an empty `/srv/some/repo` directory exists on the host (left in
    place; the no-deletion rule applies). Later runs write only under the matrix temp dirs.
11. **The deadline starts at `run_strict` entry** (after flag validation): argparse,
    `load_models` and the stdin prompt read happen before the strict handler owns the
    process. Everything the handler itself blocks on is bounded.
12. **Interactive-plan pace warnings in the matrix** run under the frozen clock with the
    faked quota readers, so the recorded stdout is byte-stable; `caller()` is shimmed to
    None there (its GLM/codex refusal has its own regression test, which still runs the
    real entry point).
13. **A rig race in the fix1 suite itself (commit `b9137f8`, production code untouched).**
    The module-scoped rig keeps every earlier test's shim calls, so
    `wait_model_call(before=0)` stopped waiting once rr3–rr10 had run the shim: rr11's
    duplicate then raced the owner to the claim lock, could claim first, counted 0
    concurrent, launched and hung to its deadline — `DEADLINE`/exit 1 instead of
    `REFUSED`/`CONCURRENCY`/75. Standalone the test always passed (rr11 was then the
    first `-p` caller); only the full-suite run exposed it. Two *different* invocation
    ids arriving simultaneously with `max_concurrent=1` legitimately race for the claim:
    one launches, the other is refused CONCURRENCY — exactly §3.4 — so the fix snapshots
    the shim-call count before starting the owner at all three wait sites (rr1, rr11,
    rr15's `--version`), making the test wait for *the owner's* call. Assertions
    unchanged; nothing weakened.
14. **The observability/guards "same as main" evidence is parity, not the brief's counts.**
    The brief's "3 checks on main" for `test_observability.py` was not reproducible under
    this session's load (both main and HEAD fail the same 7 sleep-window checks; every
    deterministic check passes on both). Rather than claim the number, both runs were
    executed against pristine `main` @ `02b361a` in the same hour under identical
    conditions and the failure sets compared — identical. Same method for `test_guards.py`
    (main also exits 1 with `Pro login, provider env stripped`).

## Fix round 2 (Codex re-review RR2-1..RR2-7)

Builder: GLM (z.ai), 16 Nov 2026. Input: `codex-review-a0r1-r2.md` (FIX-REQUIRED: 3 BLOCKING +
4 SHOULD-FIX). All seven findings accepted; every ruling applied as written. Branch
`worktree-a0r1-airoute`, one commit on top of `b9137f8`: **`f24de0a`**.

### Red → green (tests first)

The fix-round suite `scripts/tests/ai_route/test_dramabox_fix2.py` (15 items) was written first
and run against **`b9137f8`** (only test-side files present: the new suite, the shim's four new
modes, and the test bootstrap launcher; production code untouched):

- **Red on b9137f8: `15 failed in 68.07s`** — every RR2 has red tests, no exceptions, no errors.
- Green after the fix: `15 passed in 33.11s`.
- Full suite (r1a/r1b/r1c/r1d/fix1/fix2): **`122 passed in 313.48s`** under
  `systemd-run --scope -p CPUQuota=45%` with `--basetemp=/tmp/claude-0/a0r1-fix2-basetemp`
  (107 pre-existing + 15 new; the R1d snapshot baselines stayed byte-identical — their tests are
  in the run and passed unchanged).

### Per-RR2 record (all one commit `f24de0a`)

| RR2 | What was fixed (test → behaviour) | red → green |
|-----|-----------------------------------|-------------|
| RR2-1 | The owner's `.running` claim records its own resolved result path. A duplicate observer must supply a DIFFERENT `--result-json`: the owner's path (or a marker predating the field) is refused BEFORE any write — exit 2, a stderr line, a journal record, no result file, no registry touch. With a different path the observer still answers non-terminal IN_PROGRESS and writes only its own file. | `test_rr2_1_observer_with_the_owners_result_path_is_refused_before_any_write` red (the marker had no result path; the observer wrote IN_PROGRESS onto the owner's file, exit 75) → green: refusal before any write, and after the gated owner publishes, its file still reads SUCCEEDED |
| RR2-2 | `StrictEvidence` accumulates the isolation evidence (init event, tools, MCP servers, tool calls) as stream lines arrive, independent of field parsing, and it is evaluated on every exit path: parse failure, deadline, cancellation, non-zero exit, success. An ESTABLISHED violation always wins → `ISOLATION_VIOLATION` with the output discarded (no `result_text`). | `test_rr2_2_violation_wins_over_parse_failure` red (PARSE_ERROR with output retained), `…_wins_over_deadline` red (DEADLINE), `…_wins_over_cancellation` red (CANCELLED) → all green (ISOLATION_VIOLATION, Bash init cited, output discarded) |
| RR2-3 | The deadline is created before the first blocking step — the prompt read (select-bounded stdin; a pre-claim DEADLINE result is emitted if it expires). The registry `flock` is `LOCK_NB` + 50 ms sleep slices inside the remaining time (`_flock_bounded`, used by claim/publish/release). Every quota read hands the reader the remaining deadline (`claude_quota(timeout=…)`), and expiry is checked before choosing a terminal outcome — an expired deadline yields DEADLINE, never REFUSED/QUOTA_UNREADABLE. | `test_rr2_3_registry_lock_held_past_the_deadline_is_deadline` red (unbounded flock → subprocess timeout), `…_quota_read_crossing_the_deadline_is_deadline` red (SUCCEEDED, the read was unbounded), `…_quota_reads_carry_the_remaining_deadline` red (reader never called with a timeout), `…_slow_prompt_input_hits_the_deadline` red (blocked in sys.stdin.read) → all green (DEADLINE, launched=false, bounded wall clock) |
| RR2-4 | A JSON decoding failure on any stream line is sticky: the raw line is kept in the accumulator (`bad_lines`), and the terminal outcome is `PARSE_ERROR` (subject to RR2-2's isolation precedence) — never SUCCEEDED. | `test_rr2_4_corrupt_line_is_a_durable_parse_error` red (the corrupt line was dropped → SUCCEEDED) → green (PARSE_ERROR, the raw file keeps the corrupt line) |
| RR2-5 | `_open_exclusive` opens an existing file WITHOUT `O_TRUNC`, `fstat`s the descriptor (regular file, `st_nlink == 1`, owned by this user), and only then `ftruncate`s. A planted hard link keeps its content and refuses. | `test_rr2_5_hard_linked_file_keeps_its_content` red (the other name was truncated to empty before the refusal) → green (both names keep the content) |
| RR2-6 | The remote-policy identity now hashes the source name, the absence rule, the resolved cache path and the resolution rule. `strict_policy_inspect` requires BOTH confirmed rules for an absent remote cache, and models.json records `resolution_rule` (null in production → fail closed). Changing only the cache path changes the identity and the qualified run refuses. | `test_rr2_6_cache_path_change_changes_identity_and_refuses` red (identical identity → SUCCEEDED), `test_rr2_6_identity_digests_bind_path_and_resolution_rule` red (equal digests) → both green |
| RR2-7 | The `quota_file` branch is deleted from the production path AND from models.json (the key is gone; the token `quota_file` appears nowhere in `ai_route.py`). The seam is a test-only bootstrap launcher (`dbx_airun.py`, generated per rig) that imports the real script and monkeypatches `ai_route.claude_quota` before `main()` — production always calls the real reader, bounded by the deadline. | `test_rr2_7_production_models_json_has_no_quota_file_key` red (key present, null), `…_production_script_has_no_quota_override` red (branch present), `…_config_quota_override_is_ignored` red (a poisoned quota_file config was honoured → REFUSED QUOTA_5H) → all green (dead config; the reader won) |

### The three existing scripts (16 Nov 2026, same conditions as fix1)

- `test_goldfish.py`: **ALL PASS** (exit 0), unchanged.
- `test_guards.py` and `test_observability.py`: fail from this GLM session under the 45% CPU
  quota, with per-run timing-shaped failures (guards: a race-section stub timeout on one run, a
  `stub-calls.jsonl` race on another; observability: the live-file glob/unlink
  `FileNotFoundError`). **Parity re-verified against pristine `main` @ `02b361a`** in a detached
  worktree under identical conditions this round: guards fails there too (`plan: Pro login,
  provider env stripped`), observability fails with the same live-file `FileNotFoundError`.
  Pre-existing flakiness per fix1 judgement call 14 — not a regression; the deterministic R1d
  fixtures (in the 122-test suite) are the gate and are byte-identical.

### Judgement calls (fix round 2)

1. **RR2-2 on truncated streams: only ESTABLISHED violations win.** The first implementation
   evaluated `strict_violation_of` verbatim on the deadline/cancellation paths, so a child killed
   before emitting its init (hang/close_hang/stdin_stall modes) counted "no init" as a violation
   → `ISOLATION_VIOLATION` instead of `DEADLINE`/`CANCELLED` (9 pre-existing tests failed in the
   full-suite run; the fix2 file alone stayed green because its RR2-2 reds all carry positive
   evidence). Fixed by `strict_violation_of(parsed, truncated=True)` on the two truncated exit
   paths: an init event that ARRIVED and is malformed/duplicated, tools beyond StructuredOutput,
   MCP servers, or rogue tool calls still win; a stream that simply never reached its init
   because we killed the child proves nothing (absence is not evidence on a truncated stream).
   This matches the ruling's own tests, which all use a violating init, and preserves fix1's
   missing-init-on-a-complete-stream violation (RR-3) unchanged.
2. **RR2-4 supersedes one r1a expectation.** `cli_error` mode emits a corrupt stdout line after a
   valid init; under the binding RR2-4 ruling that stream is now a durable PARSE_ERROR (the CLI
   violated the stream contract), not CLI_ERROR. `test_cli_error_and_cap_outcomes`'s cli_error
   half was updated accordingly (the cap half is unchanged). The error/cap mapping itself (RR-4)
   is untouched — `err_subtype`/`is_error_cap`/`subtype_non_success` still map as before.
3. **The RR2-1 refusal writes no result file** (exit 2 + stderr + journal only): the observer's
   only supplied path IS the owner's, so writing any result would itself be the forbidden write.
   The journal line carries `outcome: REFUSED`, `refusal: RESULT_PATH_COLLIDES_WITH_OWNER`.
4. **Expiry-before-terminal is scoped to the pre-launch terminal choices** (quota read → launch,
   admission → REFUSED), which is where the review reproduced REFUSED/QUOTA_UNREADABLE. After a
   completed model run, a slow `quota_after` read degrades to `unreadable` metadata and never
   rewrites the outcome — converting a durable, paid SUCCEEDED into DEADLINE over bookkeeping
   would discard good output. The read itself is still deadline-bounded.
5. **The deadline is created after flag validation but before the prompt read.** Argparse,
   `load_models`, `strict_validate` and the result-path checks are non-blocking; the first
   blocking step is the prompt. Supersedes fix1 judgement call 11 (the prompt read is no longer
   outside the deadline).
6. **RR2-7 supersedes fix1 judgement call 4** (the models.json `quota_file` config seam): Codex's
   round-2 ruling requires a module seam. The rigs still write a `quota_file` key into their test
   HOME's models.json as a poison canary — if production ever honoured config again, the
   bootstrap-vs-file divergence test (`test_rr2_7_config_quota_override_is_ignored`) goes red.
   `test_rr10_env_quota_file_is_ignored` (fix1) now sources its windows from the bootstrap reader;
   its assertion is unchanged.
7. **The bootstrap launcher is generated per rig** (`bin/dbx_airun.py` from a template in
   `test_dramabox_r1a.py`) with this checkout's script path baked in, because the rig's bin dir is
   a temp dir. It records every quota call's `timeout` to `dbx-quota-calls.jsonl` (the RR2-3
   evidence) and supports a `dbx-quota-slow` control (a read that crosses the deadline).
8. **`strict_claim` returns the owner's result path** with the in_progress verdict (3-tuple);
   a marker without `result_path` (pre-fix2 crashes) yields None, which the caller treats as
   fail-closed (refuse the observer write). The fix1 claim unit tests were updated to the new
   signature; their assertions are unchanged or extended (the reclaim test now also asserts the
   recorded result path).
9. **One full-suite run was discarded as invalid**: production code was edited while a background
   suite run was in flight, so the rigs' subprocesses imported a half-edited `ai_route.py`
   (36 spurious failures). The run was repeated from a clean tree with no concurrent edits:
   `122 passed in 313.48s`. No code state was ever committed from the invalid run.

### Resume here

Fix round 2 is complete and committed (`f24de0a`, full suite 122 passed). Nothing uncommitted
except the deliberate leftovers: `scripts/tests/ai_route/test_zz_dbg.py` (untracked debug file,
left untracked per the brief) and `__pycache__` directories. Next: the final scoped Codex
re-review of `b9137f8..f24de0a`.

## Fix round 3 (Codex re-review RR3-1..RR3-5 — the structural round)

Builder: GLM (z.ai), 16 Nov 2026. Input: `codex-review-a0r1-r3.md` (FIX-REQUIRED: 4 BLOCKING +
1 SHOULD-FIX; RR2-4/RR2-7 closed, RR2-1/2/3/6 carried into RR3-1/2/3/5). All five accepted;
the brief fixed the shape (S1–S4) and ruled fix2 judgement call 4 overruled. Branch
`worktree-a0r1-airoute`, one commit on top of `f24de0a`: **`1ce19ad`**. Two sessions: the first
hit the z.ai 5h limit after its green full-suite run but before report/commit; the second
re-ran the full suite and the three scripts from the identical tree before committing — no code
changed between the two sessions' runs.

### Red → green (tests first)

`scripts/tests/ai_route/test_dramabox_fix3.py` (10 items) written first, run against `f24de0a`
(only test-side files present: the new suite, the shim's `no_init_viol_hang` mode, and the
bootstrap's quota-Nth-read + finalize/emit counters):

- **Red on f24de0a: `10 failed in 61.48s`** — every RR3 reproduction plus the S2 invariant, no
  errors. (An earlier `9 failed, 1 passed in 60.33s` had one spuriously-passing RR3-5 test —
  judgement call 8.)
- Green after the fix: `10 passed in 50.52s`.
- Full suite (r1a/r1b/r1c/fix1/fix2/fix3/r1d): **`132 passed in 380.54s`**, re-verified by the
  second session as **`132 passed in 333.39s`**, both under
  `systemd-run --scope -p CPUQuota=45%` with `--basetemp=/tmp/claude-0/a0r1-fix3-basetemp`
  (122 pre-existing + 10 new; the R1d snapshot baselines stayed byte-identical — their tests are
  in both runs and passed unchanged).

### Per-RR3 record (all one commit `1ce19ad`)

| RR3 | What was fixed (test → behaviour) | red → green |
|-----|-----------------------------------|-------------|
| RR3-1 | **S1: one output guard.** `_strict_output_refusal` validates `--result-json` once at startup (registry directory, every registry file via `samefile`/realpath, every live owner's recorded result path) before the prompt is read; `strict_write_result` re-checks it on EVERY result write, pre-claim prompt-timeout outputs included. A per-invocation claim ledger (`reg/<inv>/paths.jsonl`, appended under the claim lock) keeps owner paths protected after publication. RR-13/RR2-5 create rules unchanged underneath. | `test_rr3_1_pre_claim_prompt_timeout_never_overwrites_an_owner` red (the pre-claim DEADLINE landed in the owner's file, owner's SUCCEEDED destroyed) → green (exit 2, "recorded owner's result path", SUCCEEDED intact in file and registry); `test_rr3_1_registry_done_path_as_output_is_refused` red (IN_PROGRESS written into the registry's done record) → green (refused at startup before the prompt read, "registry" in stderr, owner undisturbed) |
| RR3-2 | **S3: positive evidence stands alone.** `strict_violation_of(parsed, truncated=True)` evaluates rogue tool calls, MCP use and (on a complete stream) missing init; a truncated stream suppresses ONLY the missing-init assertion. The finalize funnel runs it on every launched exit path. | `test_rr3_2_rogue_tool_call_without_init_wins_over_deadline` red (DEADLINE) and `…_wins_over_cancellation` red (CANCELLED) → both green: ISOLATION_VIOLATION, "non-StructuredOutput tool calls" cited, output discarded |
| RR3-3 | **Expiry at selection time.** The finalize funnel re-checks the monotonic deadline after every read, the post-run quota read included: `_deadline_left <= 0` converts any non-DEADLINE terminal to DEADLINE before emission (fix2 judgement call 4 overruled per the brief). | `test_rr3_3_post_run_quota_read_crossing_the_deadline_is_deadline` red (SUCCEEDED chosen after the read crossed expiry) → green (DEADLINE, `launched: true`, refusal_reason names the deadline; the first quota read stays fast so the launch is legal) |
| RR3-4 | **S4: durable barrier before emission.** `strict_publish` runs under its own 5 s bound (`STRICT_BARRIER_LOCK_S`), never the run deadline; the completion record is written+fsynced BEFORE `finalize()` emits. On barrier failure `_annotate_stuck_claim` retains the `.running` claim (barrier_stuck_ms, barrier_retry_at_ms = +10 min, barrier_outcome) so dedupe answers in_progress even for a dead owner; the emitted terminal carries `barrier: "unwritten: …"`. A publication timeout never re-enters terminal emission. Invariant: a claim is never released without a completion record. | `test_rr3_4_publication_lock_held_through_expiry_keeps_the_replay_barrier` red (SUCCEEDED overwritten by DEADLINE, owner crashed rc 1, journal showed two outcomes, the dead owner's marker was reclaimable → the paid attempt could replay) → green (exactly one SUCCEEDED emission, no completion record, claim retained+annotated, `strict_claim` answers in_progress) |
| RR3-5 | **Policy identity binds reality.** `strict_policy_inspect`'s remote branch emits `kind/resolved_path` (`os.path.realpath`, never the literal spelling)/`absent_by`/`resolution_rule` for EVERY remote source, present or absent; the digest hashes all four plus bytes-or-absent. | `test_rr3_5_present_cache_path_change_refuses` red (moved cache, identical bytes → SUCCEEDED) → green (rc 2, ISOLATION_UNAVAILABLE, "identity" in the reason); `test_rr3_5_present_remote_identity_binds_path_and_rules` red (path/rule changes kept the digest) → green (all three change it); `test_rr3_5_identity_binds_the_actual_resolution` red (`str(path)` literal was bound) → green (two literals on one real path share the identity; a retargeted literal changes it) |
| S2 | **One finalize funnel.** Every exit path builds its outcome and calls `strict_finalize`, which alone picks the terminal (precedence ISOLATION_VIOLATION > DEADLINE > CANCELLED > PARSE_ERROR > CAP/CLI > SUCCEEDED; refusals keep their outcome) and emits exactly once (`run["final_code"]` guard); `strict_emit`/`strict_write_result` are its only writing hands. | `test_rr3_s2_every_terminal_goes_through_the_funnel_exactly_once` red (0 finalize entries — the funnel did not exist) → green: SUCCEEDED, replay (0), REFUSED, DEADLINE, ISOLATION_VIOLATION, IN_PROGRESS observer (0) + owner, and pre-claim prompt timeout each (1,1) — counted via bootstrap-injected finalize/emit counters |

Node ids (the orchestrator's re-run list):

```
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_1_pre_claim_prompt_timeout_never_overwrites_an_owner
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_1_registry_done_path_as_output_is_refused
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_2_rogue_tool_call_without_init_wins_over_deadline
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_2_rogue_tool_call_without_init_wins_over_cancellation
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_3_post_run_quota_read_crossing_the_deadline_is_deadline
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_4_publication_lock_held_through_expiry_keeps_the_replay_barrier
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_present_cache_path_change_refuses
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_present_remote_identity_binds_path_and_rules
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_identity_binds_the_actual_resolution
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_s2_every_terminal_goes_through_the_funnel_exactly_once
```

### Exit paths → the one finalize funnel (`ai_route.py` @ `1ce19ad`)

| Exit path | Where | Funnel call |
|---|---|---|
| prompt read crosses deadline (pre-claim) | `run_strict` | `strict_finalize(run, "DEADLINE", False, e)` — through the guarded writer (RR3-1) |
| registry claim lock crosses deadline | `_run_strict_launched` | `strict_finalize(run, "DEADLINE", False, e)` |
| replay of a stored answer | 〃 | guarded `strict_write_result(replay=True)`, **no new terminal** |
| duplicate observer, owner's path supplied | 〃 | exit 2 + journal only — never a write |
| duplicate observer, own path | 〃 | guarded IN_PROGRESS write — non-terminal |
| cwd unresolvable / self-check refused / late cwd recheck | 〃 | CANCELLED (if SIGTERM) else ISOLATION_UNAVAILABLE |
| cancel/expiry before env or spawn | 〃 | CANCELLED / DEADLINE |
| quota_before read crosses deadline | 〃 | DEADLINE ("the quota read exceeded the deadline") |
| admission refusal (expiry re-checked first) | 〃 | DEADLINE / `strict_finalize(run, "REFUSED", …, retry_at_ms)` |
| dry-run | 〃 | releases the claim, exit 0 — never launched, no terminal |
| completed run, after the post-run quota read | 〃 | `strict_finalize(run, parsed_outcome, True, …)` — expiry re-checked at selection (RR3-3) |
| `StrictDeadlineReached` mid-run | 〃 | `strict_finalize(run, "DEADLINE", proc is not None, truncated=True)` — evidence still evaluated (S3) |
| publication barrier | inside `strict_finalize` via `_strict_barrier` | written → emission; unwritten → claim retained+annotated, terminal emitted once with the barrier note (S4) |
| output-guard refusal at emission time | `strict_emit` → `StrictOutputRefused` | finalize catches: journal REFUSED, exit 2, nothing written |

Usage errors (flag validation, the startup guard refusal, the Pro-caller rule) predate the run
context and exit 2 without an outcome emission — fix2 judgement call 5's ordering is preserved.

### Scripts and parity (second session's recheck, this tree @ `1ce19ad`)

- `test_goldfish.py`: **ALL PASS** (rc 0) — pristine main `02b361a` also ALL PASS.
- `test_observability.py`: FAIL (rc 1) with the live-file `FileNotFoundError` signature; pristine
  main fails identically — the pre-existing flake (fix1 judgement call 14).
- `test_guards.py`: FAIL (rc 1) on the `plan` race probe ("plan: Pro login, provider env
  stripped"); the prior session saw TimeoutExpired variants on this tree and a
  `stub-calls.jsonl` FileNotFoundError on pristine main under load average 30–38 — moving
  timeout-shaped signatures on both trees, in a role this diff does not touch.
- Artifacts: `/tmp/claude-0/a0r1-fix3-{goldfish,obs,guards}[-main|-recheck].txt`,
  suite logs `a0r1-fix3-suite{,2}.txt`.

### Judgement calls (fix round 3)

1. **The claim-path ledger is invocation-scoped.** Both RR3-1 reproductions are
   same-invocation, so the write-time rule refuses a fresh terminal on any path THIS invocation
   recorded (`reg/<inv>/paths.jsonl`). A path another invocation once used stays the caller's
   own choice of output location — r1a's rig legitimately reuses one `result.json` across
   invocations (26 tests, unchanged); a global rule refused them.
2. **Owner exception invocation-scoped, replay exception attempt-scoped.** The claim owner
   (token in hand) may write any path its invocation recorded; a replay may land only the
   stored answer of the exact (invocation, attempt) — r1c's replay writes (c009/c00c) pass
   unchanged.
3. **The live-marker rule skips the owner's own marker.** Without this, a barrier-stuck
   (retained, annotated) claim would block the owner's own emission — found as a real bug in
   the first green attempt (the RR3-4 owner produced no result at all).
4. **Barrier bound 5 s, stuck window 10 min.** Dedupe answers in_progress for a dead stuck
   owner within the window; after it the marker is reclaimable and an operator may clear it.
   The claim is never released without a completion record — on barrier failure it is
   retained, never cleared.
5. **RR3-3 overrules fix2 judgement call 4** (the brief said so explicitly): expiry is checked
   at terminal selection after every read, post-run quota reads included — a slow post-run read
   converts a would-be SUCCEEDED into DEADLINE.
6. **The startup guard runs after flag validation, before the prompt read** (fix2 judgement
   call 5's ordering preserved) and applies the absolute rules only; the ledger rules are
   write-time rules.
7. **The one-emission invariant lives in `run["final_code"]`**: the first finalize emission
   records the exit code and later calls return it without writing. The rr3_s2 counters are
   injected by the test bootstrap only when the module defines `strict_finalize`/`strict_emit`
   (fix2 trees unchanged); on f24de0a the red was structural — zero funnel entries.
8. **One RR3-5 red was initially spurious** (`9 failed, 1 passed`): the e2e test overwrote the
   freshly requalified models dict with a stale one, passing on f24de0a for the wrong reason;
   fixed to requalify properly, then genuinely red. Canonical red: `10 failed in 61.48s`.
9. **One full-suite run was discarded as invalid** (the fix2-judgement-call-9 mistake repeated):
   `ai_route.py` was edited (judgement call 1's scoping fix) while a background suite run was in
   flight → 7 spurious r1a failures. Killed and re-run clean from a stable tree: 132 passed.
   The first green run of the fix3 file also had 2 failures — one test bug (`stderr` read after
   the assert) and judgement call 3's real bug; both fixed before the definitive suite run.
10. **Session continuity:** the first session's evidence (red/green/suite/parity) was taken
    from its transcript and on-disk artifacts, then the full suite and the three scripts were
    re-run by the second session from the identical tree before committing — the numbers above
    are the second session's own runs where both exist.

### Resume here

Fix round 3 is complete and committed (`1ce19ad`, full suite 132 passed, re-verified 132
passed). Per the fix3 brief there is no Codex round 4 — A0-R1 ends here pending the
orchestrator's acceptance re-run of the node-id list above. Leftovers unchanged:
`scripts/tests/ai_route/test_zz_dbg.py` (untracked debug file, left untracked per the brief)
and `__pycache__` directories.

## Fix round 4 (orchestrator finding F4 — the stuck-claim replay window)

Builder: GLM (z.ai), 16 Nov 2026. Input: `a0r1-fix4-brief.md` (Opus, the orchestrator's own
finding — no Codex round; the orchestrator verifies by re-running the tests). F4: on barrier
failure `_annotate_stuck_claim` stored only the outcome name plus a 10-minute
`barrier_retry_at_ms`, and `strict_claim` answered `in_progress` at that same `retry_at` —
after which a dead owner's marker was reclaimable and the A0-D reconciler (retrying at
`retry_at_ms`, `llm/reconciler.py:274`) re-executed the paid attempt. That broke the S4
invariant. Branch `worktree-a0r1-airoute`, one commit on top of `1ce19ad`.

### Red → green (tests first)

- Red on `1ce19ad`: **`3 failed in 12.90s`**, each red exactly at the brief's reproduction:
  - `test_f4_dead_owner_past_window_replays_and_repairs` — the claim RECLAIMED the dead
    owner's marker and re-executed the attempt (rc 0, fresh SUCCEEDED, no replay message);
  - `test_f4_dead_owner_inside_window_replays_too` — answered `in_progress`
    ("this invocation attempt is already running elsewhere; non-terminal answer, retry later");
  - `test_f4_owner_barrier_retry_publishes_and_clears` — the terminal carried
    `barrier: 'unwritten: the publication lock exceeded the deadline; the claim is retained
    so the attempt cannot replay'` after a single barrier attempt.
- Green after the fix: `3 passed in 11.54s` (plus the adjusted fix3 RR3-4 green in the same
  run of both files: `4 passed in 31.12s`; the whole fix3 file: `10 passed in 57.56s`).
- Full suite (r1a/r1b/r1c/fix1/fix2/fix3/**fix4**/r1d): **`135 passed in 379.92s`** under
  `systemd-run --scope -p CPUQuota=45%` with
  `--basetemp=/tmp/claude-0/a0r1-fix4-basetemp` (132 pre-existing + 3 new; the R1d snapshot
  baselines stayed byte-identical — their tests are in the run and passed unchanged).

### What changed (`scripts/ai_route.py`)

- **F4-1 — the stuck marker carries the answer; the next claimant repairs the barrier.**
  `_annotate_stuck_claim` now stores the FULL terminal result record (`barrier_result`)
  durably (the §3.5 write path: fsync + directory fsync). In `strict_claim`, under the
  registry lock it already holds: a marker with a valid `barrier_result` whose owner is not
  alive gets its completion record written (`done`, only if absent), the marker cleared, and
  `("replay", barrier_result)` returned — no launch, whatever the clock says. A LIVE stuck
  owner answers `in_progress` with a SHORT retry (`STRICT_STUCK_RECHECK_MS` = 5 s): it is
  still retrying the barrier itself (F4-2), and once it dies the replay is immediate.
  The 10-minute window is deleted (`STRICT_STUCK_RETRY_MS` and `barrier_retry_at_ms` are
  gone): a stuck claim is never reclaimable by time, so the reconciler's retry at
  `retry_at_ms` can only ever meet a replay of the stored terminal, never a second execution.
- **F4-2 — the owner retries the barrier before it exits.** `_strict_barrier` retries
  `strict_publish` `STRICT_BARRIER_ATTEMPTS` (3) times, each under its own
  `STRICT_BARRIER_LOCK_S` (5 s) bound with a 0.25 s gap — never the run deadline (S4). A
  publication lock held past one attempt no longer strands the terminal. Success clears the
  marker (as before); final failure annotates the claim with the full terminal. The
  emission count stays exactly one: the retry loop touches only registry state, the result
  file is written once by `strict_emit` after the barrier returns, and the "unwritten"
  message now says the claim "is retained **with its terminal**".
- Out of scope, unchanged: an owner killed mid-run with no terminal (its dead marker — no
  `barrier_result` — stays reclaimable exactly as the spec says).

### RR3-4 assertions adjusted (the brief's allowance)

Two assertions in `test_dramabox_fix3.py::test_rr3_4_publication_lock_held_through_expiry_
keeps_the_replay_barrier`, both about the deleted retry window; the behaviour the test
protects (no re-EXECUTION of the paid attempt, one emission) is unchanged and now stronger:

1. the marker assertion `barrier_retry_at_ms > now` became
   `barrier_result.outcome == "SUCCEEDED"` (the marker now carries the full terminal);
2. the final `strict_claim` probe changed its expectation from `in_progress` to `replay` —
   the probe now also verifies the repair (the completion record written from the stored
   terminal, the marker cleared).

### Judgement calls (fix round 4)

1. **Old-format stuck markers (fix3-era, no `barrier_result`)**: dead → reclaimable
   immediately (the time window is gone for them too); alive → the plain live-owner
   5-minute retry, not the short one. No such markers exist outside fix3-era runs — the
   role has never run in production.
2. **`barrier_outcome` kept on the marker** next to `barrier_result`: redundant but
   one-line grep-able; nothing reads it.
3. **The retry loop is not deadline-bounded** (S4: the barrier runs after the run; the
   operation deadline may already be past). Worst case ~15.5 s added to an already-failing
   finalize, with the child dead — bounded, and it only runs while the barrier keeps failing.
4. **The repair writes the registry's `done` record directly via `write_json_durable`** —
   the registry writing its own files bypasses the S1 output guard by design, under the lock
   it already holds.
5. **Tests 1–2 exercise the full CLI path** (a second complete invocation), not just
   `strict_claim`, so "the shim was never launched" is a real assertion (shim-call count
   unchanged); the stored terminal carries a distinctive `session_id` so a replay of it can
   never be confused with a fresh execution.
6. **Test 3's red-ness rides on the 7.5 s lock hold** outlasting old-code's single 5 s
   attempt: the gate shim reaches finalize ~0.1–0.5 s after the gate opens, so both margins
   are >2 s.
7. **Scripts and parity**: a glob run of `scripts/tests/ai_route/` aborted at collection on
   the three probe scripts (`test_goldfish`/`test_guards`/`test_observability` run live
   subprocess probes at import time; load average 25–28). Run individually per the fix3
   protocol: `test_goldfish.py` **ALL PASS**; `test_guards.py` FAIL (rc 1, the plan race
   probe) and `test_observability.py` FAIL (rc 1, the live-file FileNotFoundError) — both
   reproduced identically on a pristine `main` checkout @ `02b361a` (parity artifacts
   `/tmp/claude-0/a0r1-fix4-{guards,obs}[-main].txt`), the documented pre-existing flakes
   (fix1 judgement call 14) in roles this diff does not touch. The definitive suite run is
   the 8-file dramabox set above.

Node ids (the orchestrator's re-run list):

```
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_dead_owner_past_window_replays_and_repairs
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_dead_owner_inside_window_replays_too
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_owner_barrier_retry_publishes_and_clears
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_4_publication_lock_held_through_expiry_keeps_the_replay_barrier
```

### Resume here

Fix round 4 is complete and committed on top of `1ce19ad` (full suite 135 passed). A0-R1
ends here pending the orchestrator's acceptance re-run of the node-id list above. Leftovers
unchanged: `scripts/tests/ai_route/test_zz_dbg.py` (untracked debug file, left untracked per
the brief) and `__pycache__` directories.

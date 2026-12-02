B2 FIX2: DONE

Base `c93e464a676fc0dcf3860dfb6267058f4b3e40cf` → head `b5f15a43a1595c91bb238cab2107300811706dc6` (`feat/b2-intake`,
one commit, worktree clean). Paths are under `microdrama/src/microdrama/`; tests are under
`microdrama/tests/integration/v3/`. Every red line below is the FINAL test run against a `git archive`
export of the base (12 tests red on `c93e464`).

| # | What changed | Red on `c93e464` | Green test |
|---|---|---|---|
| **F1** | Way 1 (pure function of the frozen request). `testing/fakes/llm_gateway.py:236`: `AutoSettlingFakeGateway(request_for=…)` rebuilds a record on `get_status` from the persisted frozen request. `llm/step.py:600` `frozen_request_text`. `pipeline/handlers.py:673` passes the resolver. | `a fresh worker could not poll the call an earlier worker submitted: NEEDS_RECONCILIATION {'detail': 'the gateway no longer knows an invocation it previously accepted'}` | `test_story_v3_propose.py::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted` |
| **F2** | `llm/step.py:898`: the admission seam runs at every begin/rearm that STARTS an operation; a begin that replays a `SUBMITTED`/`RUNNING` operation skips it, so the call is polled and settled first. The fence still runs before every new attempt. | `the in-flight call was never settled: the provider operation is SUBMITTED (job CANCELLED)` | `…::test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`. Fix1's test (b) (`test_the_composed_story_step_fences_a_repair_attempt_on_stale_content`) stays green. |
| **F3** | `pipeline/mocks.py:213`: the count is read from the INTAKE block's own `requested episode count: N` line (markers shared with `story_v3/prompts_b2.py`), from the gateway request's JSON `prompt`. | `the mock proposed the count named in the idea, not the selected 24: FAILED {'detail': 'proposals[0].episode_count: 20 != the requested 24 (C-M15); …'}` (and the 20/24 mirror) | `…::test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea` (2 cases; LOCK opens) |
| **F4** | (i) `pipeline/mocks.py:92`: two default stories with their own premise, escalation and ending. (ii) `story_v3/propose.py:155`, `:214`: minted ids, digits (ASCII and Thai), the label words slot/option/variant and single-letter labels are set aside before the comparison. | (i) `AssertionError: premise` (identical once slot numbers are removed). (ii) `a round whose proposals differ only by a slot number or label landed: {'kind': 'SUCCEEDED', …}` (2 cases) | `…::test_the_default_mock_proposals_differ_in_premise_escalation_and_ending`; `…::test_proposals_that_differ_only_by_a_slot_number_or_label_are_not_distinct` (2 cases). The default round passes the check through the F3 test and the composed-worker test. |
| **F5** | `story_v3/lock_gate.py:231`: more than 16 notes is refused with `SchemaInvalid` naming the limit, before anything commits. `story_v3/propose.py:90` reads the cap from the contract; `:237` `note_refs` never truncates; `:302` `resolve_note_refs`; `:320` `round_notes`; `:461` the handler's own check before any model call. | `DID NOT RAISE SchemaInvalid`; `a round that cannot name all 17 notes was saved anyway: {'kind': 'SUCCEEDED', …}`; `ImportError: cannot import name 'round_notes'` (2 tests: no resolver existed) | `test_v3_lock_decisions.py::test_a_revise_with_more_notes_than_a_round_can_name_is_refused`; `test_story_v3_propose.py::test_an_approval_with_more_notes_than_the_round_can_name_never_loses_one`, `…::test_free_text_note_keys_and_sixteen_notes_save_every_ref` (16 notes, each resolves; `raise-stakes` → `Raise Stakes`), `…::test_suffixed_duplicates_and_repeated_keys_resolve_to_their_own_notes` |
| **F6** | Way (a). `story_v3/prompts_b2.py:100` `PROPOSAL_PROMPT_VERSION = 2`; `:91` v2 is v1 plus one documented sentence; `:38` the v1 text is byte-identical to its registered row; `:254` registers every version; `story_v3/propose.py:376` renders the note-line shape of the job's own pin. | `the targeted-Revise call frozen under prompt version 1 did not replay: NEEDS_RECONCILIATION {'detail': 'Failed refused: provider operations still in flight (…=SUBMITTED)…'}` | `…::test_a_revise_call_frozen_under_the_old_prompt_version_replays_byte_exact`; guard `…::test_the_registered_version_one_prompt_row_never_drifts` |

**F5 ruling applied, no NEEDS RULING.** The cap lives in B1's contract (`ProposalRoundV3.revision_note_refs`,
`max_length=16`). B2 can read it at the command (the model field's metadata), so the limit is read from there and the
contract is untouched.

**Runs.** Green: the B2 integration files, `test_fence`, `tests/unit/llm`, the serve-entries and pipeline-world unit
files (279 passed); the four B2 files after the last edit (47 passed). `make lint` and `make contracts-check` clean
(146 schemas). `make check` and the full suite were not run, as instructed.

**Tests changed because of the findings.** Fix1's F5 test part (b) (seventeen seeded notes save sixteen) encoded the drop
and is replaced by the three F5 tests. The shared fixture `_valid_output` is now materially distinct, because F4 (ii)
refuses bodies that differ only by a slot number. Fix1's F9 test registers its bumped version at
`PROPOSAL_PROMPT_VERSION + 1`. The intake test pins the constant instead of `1`.

**Design-note edits** (`B2-design-note.md`, main checkout, not committed):
- §5: `PROPOSAL_PROMPT_VERSION = 2`; the registration registers each version; a new "Fix round 2 (§14 F6)" block with
  both hashes and the choice of way (a) over way (b).
- §6 step 1: the note-line shape follows the pinned version; an over-long approval is refused before any model call (F5, F6).
- §6 step 3: the distinctness comparison sets slot decoration aside (F4).
- §6 step 5: one ref per note, never truncated (F5).
- §8 REVISE: the note cap at the command boundary and how every ref resolves (F5).
- §10: F1 (the gateway's `request_for` over the persisted frozen request), F2 (the seam admits new work only; settle
  first, then fence), F3, F4.
- §14 (new): the six pins, the §13 rows they supersede, test homes, the assumption below.

**Open questions**
1. **F6 assumption.** Fix round 1 is unmerged, so I assumed no persistent registry holds a version-1-pinned call frozen
   with the target-aware render. Such a call would not replay; it quarantines loudly.
2. **A3's note now reads imprecisely.** Its §3.2 row says the admission seam runs at the top of every
   `_begin_under_lease`. The refinement is recorded in B2 §10 and §14; I did not edit A3's note (out of scope). Card.
3. **F4 judgement call.** Setting digits aside means two proposals that differ only by a number (a year, an amount) are
   refused as "not materially distinct" and cost one repair attempt.
4. **F3 residual.** A forged `=== END INTAKE ===` line inside an idea cuts the block short and the count falls back to
   24. That fails C-M15 loudly when the selected count differs; it is never silent.

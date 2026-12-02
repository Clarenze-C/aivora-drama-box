B2 FIX2: DONE. All six open BLOCKING findings are fixed in one commit, `b5f15a4`, on `feat/b2-intake` (base `c93e464`, worktree clean, not pushed).

Each finding has a test that is red on a `git archive` export of the base and green at the head:

| # | What changed | Green test |
|---|---|---|
| **F1** | Way 1. The staging gateway rebuilds a call's record on poll from the persisted frozen request (`llm_invocations.frozen_call_text`), so a fresh worker settles the call an earlier worker submitted. | `test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted` |
| **F2** | `LlmStep` runs the admission fence only at a begin/rearm that starts an operation. A begin that replays an in-flight call skips it, so the call is polled and settled first and the fence decides afterwards. | `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` |
| **F3** | The mock reads the count from the INTAKE block's own line, from the gateway request's JSON prompt, not from the idea text. | `test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea` |
| **F4** | Two default mock stories with their own premise, escalation and ending; the distinctness check sets aside slot numbers and labels before comparing. | `test_the_default_mock_proposals_differ_in_premise_escalation_and_ending`, `test_proposals_that_differ_only_by_a_slot_number_or_label_are_not_distinct` |
| **F5** | A Revise with more than 16 notes is refused at the command boundary with a `SchemaInvalid` that names the limit; nothing commits. Refs are never truncated, and `round_notes` resolves each saved ref back to its stored note. | `test_a_revise_with_more_notes_than_a_round_can_name_is_refused`, plus three tests in the propose file |
| **F6** | Way (a). The target-aware Revise render is prompt version 2. Version 1's text is unchanged and still registered, and a job renders by its own pin. | `test_a_revise_call_frozen_under_the_old_prompt_version_replays_byte_exact` |

- **F5 ruling:** no NEEDS RULING. The cap lives in B1's contract, and B2 can read it there, so the limit is read from the contract model and the contract is untouched.
- **Runs:** the B2 integration files, `test_fence` and `tests/unit/llm` pass (279), and the four B2 files pass after the last edit (47). `make lint` and `make contracts-check` are clean. `make check` and the full suite were not run, as instructed.
- **One near-miss:** an edit dropped a blank line inside the version-1 prompt text and no existing test noticed. I restored it, confirmed it byte-identical to the base, and added a hash guard test.

Things you might not expect:
- **The fix is in `llm/step.py`, not only `handlers.py`.** F2 is resolved in A3's step, because only the step knows whether a begin creates work or replays an existing call. Fix1's repair-attempt fence still holds.
- **The shared test fixture `_valid_output` changed.** It differed only by slot numbers, so the F4 check would have rejected it; it is now materially distinct.
- **Fix1's F5 test part (b) was replaced.** It asserted that seventeen notes save sixteen, which is the drop F5 removes.
- **A3's design note is now slightly imprecise.** It says the seam runs at the top of every begin. I recorded the refinement in B2's note and did not edit A3's.

Open questions:
1. F6 assumes no persistent registry holds a version-1-pinned call frozen with fix1's render. Fix1 is unmerged, so I believe none does; such a call would quarantine loudly.
2. F4's check also refuses proposals that differ only by a number such as a year, costing one repair attempt.
3. The A3 note correction is a card candidate; I did not file it in Mission Control.

The design-note edits (§5, §6, §8, §10, and a new §14) and these open questions are listed in the report at `docs/microdrama-system/v3-workflow/b2-fix2-REPORT.md`.

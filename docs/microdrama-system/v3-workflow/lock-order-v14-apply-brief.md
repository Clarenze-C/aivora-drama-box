# Apply the Codex critique to the LOCK-ORDER v1.4 draft (doc job, no code; one round)

Orchestrator: Opus, 21 Nov 2026 (GLM weekend driver). Inputs: `LOCK-ORDER-v1.4-draft.md` (yours) and Codex's critique
`codex-lock-order-v14-critique.md`, both in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/`.

1. For every BLOCKING and SHOULD-FIX finding, either fix the draft or reject the finding with a reason grounded in the
   sources or the code (file:line). NITs: fix if trivial.
2. Write `lock-order-v14-critique-rulings.md`: one line per finding, `ACCEPTED — <change>` or `REJECTED — <reason>`.
3. Update the draft's version row to `DRAFT (GLM) + Codex critique applied`. **Don't edit `LOCK-ORDER.md`**; the orchestrator
   accepts the draft later.

Write no code, launch nothing, commit nothing. Final message: first line `LOCK-ORDER v1.4 APPLY: DONE` (or `BLOCKED`),
then counts accepted/rejected and any finding you could not settle, in under 10 lines.

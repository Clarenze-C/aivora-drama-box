VERDICT: GO

CHECK:

- F1 CLOSED — K4 correctly describes the cycle. Both paths prelocking their entire affected sets FOR UPDATE in id order, before membership inserts or updates, removes it. The implementation defect remains open. [Draft:197](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md:197)
- F2 CLOSED — Member prelocks before membership inserts eliminate the FK KEY SHARE upgrade; the reordered C tail agrees. [Draft:79](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md:79)
- F3 CLOSED — Matches `9757d42`: recovery/outcome take attempts → intents; claim takes intents with SKIP LOCKED, inserts its own attempt, then updates the held intent. Later sender changes preserve this order. [Draft:162](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md:162)
- F4 CLOSED — Correctly identifies the counter upsert as a waiting update and describes immediate enqueue emits interleaved within the firing transaction. [Draft:95](/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/LOCK-ORDER-v1.4-draft.md:95)

NEW (caused by the fixes only):

- None.
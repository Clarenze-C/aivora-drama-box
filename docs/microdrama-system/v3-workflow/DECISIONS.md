# Drama Box v3 workflow — operator decisions (source of truth for the spec)

Recorded by the Opus orchestrator from the operator's own words, 11 Nov 2026. The spec must not
contradict these. Changes need a new dated entry here.

## The 10-step workflow (operator, 11 Nov)

1. **Script Maker.** Either the system generates ideas from trend research, or the operator enters a
   one-line drama title (e.g. *GOD OF KITCHEN: homeless man is a kitchen prodigy*). → **LOCK**.
2. **LOCK generates** the storyline, the number of episodes, cliffhangers and secrets: the season
   bible and character briefs.
3. **Episode builder** constructs **all** episodes: the props, characters, cliffhanger and reveal in
   each.
4. **Character bible.** From the episode plan we know which props and characters are needed.
   - Generate 2–3 variants of each character, **picked SFW-picks style**, multi-angled.
   - Each character's voice: 2–3 variants, picked.
   - All required props, and location photos in 2–3 variants each, picked.
   - Use Joey's **castkit**.
   - This locks voice, character, prop and location consistency.
   - **Wardrobe:** different clothing for characters on different days and episodes. The operator
     explicitly flagged this as easy to miss.
5. **Joey's shotcaller v2** directs the individual shots.
6. **Image/reference-to-video on Pika H3 Flex**, using the character-bible assets and Pika's
   built-in voice, conditioned on the voice reference created in step 4.
7. **FFmpeg** + captions + transitions + background music + other SFX.
8. **Review + approve** → sent to the scheduler.
9. **Multi-language captions,** social hashtags and captions, and a thumbnail/cover generator.
10. **Teaser maker:** post before episode 1.

## Decisions (operator answers, 11 Nov)

| # | Question | Decision |
|---|----------|----------|
| D1 | Review the story text before spending on assets? | **Yes: a STORY LOCK** after steps 2–3 (bible + all episode outlines), before step 4. |
| D2 | Voice candidate source | **ElevenLabs or Chatterbox generate the reference voice sample** per character. The chosen sample is then used as the voice reference in Pika H3 Flex's built-in audio. Orchestrator facts (11 Nov): ElevenLabs supports Thai on `eleven_v4`, `eleven_v4_turbo`, `eleven_v3` and `eleven_v3_conversational` (not `multilingual_v2` or `flash`/`turbo v2.5`); the API key is present. Chatterbox `0.1.7` (in SPECTRE studio's venv) supports 23 languages and **not Thai**. |
| D3 | When step 9 metadata runs | **Draft before Gate 2.** The operator edits, then approves the video, text and thumbnail together. Nothing is published unreviewed. |
| D4 | Spec start | **Start now, covering every detail** so the wrong thing is not specced. |
| D5 | UI location | **dramabox.aivora.agency.** It does not resolve as of 11 Nov 02:00Z. DNS, TLS and deploy are operator-authorised steps. |
| D6 | UI shape | **A checkout-style stepper with tabs for steps 1–10.** Each step with generation shows its own progress bar. The UI must show which steps need a click on Next or Approve before the next stage. |
| D7 | Completeness | The orchestrator must double-check that nothing in the pipeline is missed. Wardrobe is the operator's example. |

## Implied gates (to confirm in the spec review)

| Gate | Step | What is locked |
|------|------|----------------|
| LOCK | 1 | Title/idea and the season direction |
| STORY LOCK | after 3 | Bible, episode count, every episode's outline, cast, props, locations, reveals and cliffhangers |
| CAST LOCK | 4 | Chosen character variants, multi-angle sheets, outfits per story day, props, locations, voices |
| Gate 2 | 8 | Per episode: video, captions in every language, hashtags, social captions, thumbnail |
| Teaser approval | 10 | Teaser video and metadata before episode 1. It may reuse the Gate 2 flow |

## Operator answers to the REQUIREMENTS open questions (11 Nov)

| Q | Decision |
|---|----------|
| Q1 | **About 2-minute episodes, 20–30 episodes per season, 1 episode released daily**, so one series runs about 30 days. The season can be **extended** depending on viewership. Pacing: high-quality, **slower, cinematic**, not the generic fast microdrama feel. |
| Q2 | Defaults OK: **1 take per shot** plus automatic QA retries, fixed at Gate 2 via Revise; **no storyboard gate**. |
| Q3 | Production pace is decided **after measuring the real cost per episode and the quota used per provider/subscription**. That makes a cost and quota meter plus a pilot measurement mandatory before a full season. |
| Q4 | Defaults OK: **daily at 19:00 Thailand time**; teaser **3 days before episode 1**. |
| Q5 | Captions: **Thai (burned in) + English + Mandarin**. Vietnamese, Bahasa Indonesia and others come later. |
| Q6 | Platforms: **YouTube Shorts, TikTok, Facebook**. Instagram is out; the operator believes it can't monetise. Orchestrator note: our Facebook capability record currently **holds** the AI-disclosure route, and T032 must verify Facebook AI labelling and the 2-minute format route. |
| Q7 | Telegram notifications, but through a **dedicated "Dramabox Bot"**, not JARVIS. |
| Q8 | Default OK: **Nano Banana Pro** for characters, outfits, props and locations. Its quota is shared with ARISA SFW, so only one Nano Banana process may run at a time. |
| Q9 | Music: **YuE2 instrumentals**. SFX: **ElevenLabs Sound Effects v2**. |
| Q10 | OK: **US$10 per episode cap** until T031 measures the real cost; season cap = episodes × cap. |
| Q11 | A **short recap of the last episode at the start** of each episode, and a **CTA at the end of each episode**. ("End card" means a few seconds at the end of every episode, not a separate episode.) |

**Orchestrator facts (11 Nov):** the ElevenLabs account is on the **free tier**: 10,000 credits a month (6,800 used; resets 12 Nov 00:45Z), 3 custom voice slots (2 used), no voice cloning, and free plans have no commercial licence. **A paid plan is needed before the first real season**: an operator purchase decision.

## D2 revised — voice source is Botnoi (operator, 11 Nov, later the same day)

**Supersedes D2's ElevenLabs/Chatterbox choice for character voices.**

- **Botnoi Voice** (native Thai AI TTS, https://voice.botnoi.ai/developer/api) generates each character's
  reference voice.
- Botnoi has built-in voice **expressions**. For each character we create **expression variants** (e.g.
  neutral, happy, sad, angry). Each shot attaches the **variant that matches the scene's emotion** as its
  Pika H3 voice reference. Example: the happy variant when the character is happy.
- **ElevenLabs remains the SFX source** (Sound Effects v2, per Q9). It is no longer the voice source.

Orchestrator facts (11 Nov), from a Context7 mirror of the Botnoi API reference; the official page renders
client-side and could not be read directly:
- `POST https://api-voice.botnoi.ai/openapi/v1/generate_audio` (V1) and `.../generate_audio_v2` (V2 premium).
- Header `botnoi-token`.
- Fields: `text`, `speaker` (an ID), `volume` 0.1–2.0, `speed` 0.5–2.0, `type_media` `mp3|wav`,
  `save_file`, `language` (`th`).
- Response: `audio_url` + `message`.
- **That reference documents no emotion/expression field**, no speaker-list endpoint, and no pricing or
  licence terms. The operator must confirm how expressions are selected (a field, or per-expression
  speaker IDs) and the plan and commercial terms.

## D2 refined — Botnoi expressions are manual uploads (operator, 11 Nov)

- The Botnoi **API only has v1/v2**. **Expressions exist only in Web Studio V4 (Beta)**, as inline tags,
  and **not all voices have V4**:
  - vocal actions: `[breath] [cough] [exhale] [sniff] [sneeze] [struggle] [sleep] [speak] [laughter] [sigh]`;
  - emotional reactions: `[surprise-ah] [surprise-oh] [surprise-wa] [surprise-yo] [dissatisfaction-hnn]`;
  - conversational cues: `[confirmation-en] [question-en] [question-ah] [question-oh] [question-ei] [question-yi]`.
- **So voice samples are made by the operator in Botnoi Web Studio V4 and uploaded into Drama Box.** The
  system prepares a per-character casting sheet (the expressions needed, a Thai script per expression with
  suggested tags), validates and normalises the uploads, records provenance, and binds them at CAST LOCK.
- Every speaking character must use a **V4 voice**, and the same voice across all its expressions.
- The Botnoi API is not on the critical path.

## Recurring extras become characters (operator, 11 Nov)

"For extras that appear more than once in the episode/series, we need to generate them as character
bibles as well. Example: secretary, personal doctor, etc." The spec implements three tiers:
- `PRINCIPAL`;
- `SUPPORTING`: recurring roles, auto-promoted when a role appears in ≥2 episodes, has any line, or is
  framed recognisably in ≥2 scenes; the operator can toggle at STORY LOCK. They get a lighter but locked
  package: face, front + face views, 2 expressions, outfits per day, and a voice only if they speak;
- `EXTRA`: one-off background roles.

Proposed alongside, pending the operator: raise the speaking-character cap from 3 to 5 per episode (≤2 per
shot).

## Operator, 11 Nov (later the same day)

- **O-12 resolved:** the speaking-character cap is **5 per episode** (≤2 per shot). **Recurring roles are
  auto-detected** (the `SUPPORTING` tier).
- **SFX:** ElevenLabs Sound Effects via **OpenRouter or fal.ai, whichever is cheaper**. A paid ElevenLabs
  plan is therefore not required, but the reseller's commercial-use terms must be verified.
- **Dramabox Bot:** the operator supplied the token for **@AIVORA_DramaBox_Bot** (id 9266503313, verified
  with `getMe`). It is stored as a FILE credential at `/root/.secrets/drama-box/dramabox-bot.token` (0600).
  - The token was pasted in chat, so it also exists in local root-only logs (`~/.claude/logs/user_prompts.jsonl`,
    the tool logs and the session transcript). **Rotate it with BotFather `/revoke` before going live**, and
    write the new token from the operator's own shell (`read -rs`).
  - The destination chat ID is pending: the operator must send `/start` to the bot.
- **Bot destination:** the operator sent `/start`. The private chat ID is stored at `/root/.secrets/drama-box/dramabox-bot.chat_id` (0600). A test message was delivered on 11 Nov (message_id 5).
- **O-11, Botnoi commercial use (operator, 11 Nov):** "There's no documentation anywhere about licenses on Botnoi website at all. But since its sales page specifically says Ads and product videos, Stories and audiobooks, I don't see any issue." **Operator-accepted basis.** Every Botnoi voice rights record stores this as `basis = OPERATOR_ATTESTED (Botnoi sales-page use cases: ads/product videos, stories, audiobooks; no licence document found; 11 Nov 2026)`, so it can be revisited if Botnoi publishes terms.

## Operator decisions on the final-round critique (11 Nov)

- **V3R-3, mixed emotions in one shot:** "Use the dominant emotion, but in the prompt specify his
  expression as he says whatever line. This maintains continuity rather than having the character suddenly
  switch from neutral to angry."
  - Spec: dominant = the line with the longest estimated spoken duration (a tie goes to the earlier line).
  - The prompt states each line's expression.
  - A missing or unapproved variant blocks dispatch.
- **V3R-11, base voices:** "I need the system to suggest and shortlist the 2–3 voices first (no need to
  generate). I will then generate the neutral and the type of expressions."
  - Spec: the system ranks an **operator-curated Botnoi V4 voice catalogue** (superseded 11 Nov: see "D2 update: Botnoi voice catalogue sources" below; public speaker-list endpoints exist)
    against each voice descriptor, and shows 2–3 suggestions with reasons.
  - The operator auditions them in Botnoi, records the pick, then generates and uploads the neutral and the
    expressions.
- The master spec is final at **v0.3** after two Codex critique rounds. The v0.1 baseline is pinned
  (`SPEC-v3-v0.1.md`, sha256 0a2677c9…).
  *(13 Nov: the master v0.4.6 folded its inherited v0.1 clauses and acceptance tests in; the v0.1/v0.3 snapshot
  files were removed and remain in git at `5d79ae8`.)*

## D2 update: Botnoi voice catalogue sources (operator + orchestrator, 11 Nov, ~12:20Z)

### What the operator said

- Speaker IDs are listed at https://voice.botnoi.ai/llms.txt.
- The marketplace (https://voice.botnoi.ai/marketplace/selectvoice) has **1,373 voices: 748 Botnoi Cast
  and 491 community voices**.
- Web Studio has character archetypes: grandma/grandpa voices, monk voices, and so on.

### What the orchestrator checked

- **Public speaker-list endpoints exist**, and need no token:
  - `GET https://api-voice.botnoi.ai/openapi/v1/get_speaker_data`: 373 voices, 116 Thai;
  - `GET https://api-voice.botnoi.ai/openapi/v1/get_speaker_data_v2`: 70 voices, 46 Thai.
- **The metadata per voice:**
  - gender;
  - age group (`Child` / `Teens` / `Adult`);
  - voice style, including **regional accents** (Northern 22, Southern 17, Northeastern 15 among the
    Thai V1 voices);
  - speech style, speed, a price tier and a sample WAV URL.
- A snapshot is in `botnoi-api-speakers-2026-11-11.csv` (443 rows, 162 Thai).
- **Correction (orchestrator, 12 Nov):** the API list **does** contain monk voices, but nothing in their
  names or style fields says so:
  - `582` Dhammanit (ธรรมนิตย์) and `583` Namo (นะโม) are labelled only "Male, Adult, Storytelling;
    Narrating";
  - their sample files are `vc_ctb_monk_paradon` and `vc_ctb_monk_sommha`;
  - the operator searched for "monk", found nothing, and then found it in Studio.

  The API's Thai `age_style` has only Child (12), Teens (38) and Adult (112), with no elderly category.
  Older-sounding voices sit under Adult (for example `19` Uncle Warm and `27` Aunty Grace).

  So the phase C importer can't infer archetypes from the API fields. Archetype labels (monk, elderly, …)
  come from operator additions or Studio. `ctb` in a sample filename **may** mark a contributed/community
  voice. That is unconfirmed, so the operator checks in Studio before using one (rule 4).
- *(Original 11 Nov text, superseded by the correction above:)* **The API lists contain no elderly or monk voices.** Those archetypes exist only in the marketplace
  and Studio.
- **V4 is Studio-only:** "not in the public API yet: the API serves V1 and V2". V4 costs 2 points per
  character, charged when the voice is created; downloads are free.
- llms.txt says nothing about licences; it says to check the website terms.

### Rulings

**This supersedes the earlier "Botnoi has no voice-list API" note under V3R-11.**

1. **The catalogue has two sources.**
   - **(a) Auto-imported** from the two public endpoints by a phase C importer, which refreshes it and
     stamps `last_verified`.
   - **(b) Operator additions** in `botnoi-v4-voices.csv`: marketplace and Studio voices that the API
     doesn't list, especially the archetypes (elderly, monk, …).
2. **`has_v4`** is confirmed by the operator in Studio. A voice with unconfirmed V4 may be shortlisted,
   but is flagged "confirm V4 in Studio".
3. **The shortlist matches on** gender, age group, accent (a regional Thai accent is a casting asset for
   Isan, Northern and Southern characters) and voice/speech style.
4. **Community voices: orchestrator default, pending operator confirmation.** Community voices may carry
   their creators' own terms. **Shortlists default to Botnoi Cast and API voices.** A community voice
   needs the operator's explicit per-voice approval, recorded in its rights record, since the O-11
   attestation covers Botnoi's own voices.

## T031 benchmark inputs (operator, 12 Nov)

- **Rights route for the private benchmark: CONFIRMED.** The benchmark runs under the MiniMax H3 Community
  License (Pika H3 Flex adapters); outputs are viewed privately from Singapore/Thailand only. Recorded as
  the operator's attestation.
- **Release-territory question:** the operator declined vendor contact. Their words: "No worries as many
  microdramas are already made with Pika and Minimax H3." Release rights stay T032/T033 evidence; this
  attestation covers the private benchmark only.
- **Thai listener for one-time calibration: available** (operator: "Yes"). Name and access are recorded
  at sign-off.
- **Reference images: GO.** Nano Banana Pro, two original adult fictional characters:
  - A (male, about 30) and B ("May", female, about 28);
  - candidates first, operator picks;
  - then A's home outfit (S08), the office and home sets, and envelope-01.
- **Botnoi Studio archetypes (operator):** Studio has **7 monk voices, 2 grandpa, 2 grandma, Ananda (little
  boy) and Bow (little girl)**. None is API speaker 582 or 583, so those two are additional API monk
  voices. All of these are Studio-only additions for `botnoi-v4-voices.csv`, entered with their Studio
  names when a season casts them. The T031 benchmark needs none of them.
- **Reference picks (operator, 12 Nov): A = A2, B = B2.** Files: `media/samples/drama-box-t031-refs/2026-11-12-r1/A2.png`
  and `B2.png`, with their sha256 in `t031-benchmark/references-r1-manifest.jsonl`. A-home (S08) is an edit
  of A2.

## D2 revised again: one neutral voice reference per speaker (operator, 12 Nov)

- **Operator:** "Expressions dont really work in Studio. I have to add in the tags in the middle of the
  sentences. And there are limited: sigh, breath, exhale, sniff, cough, sneeze, ahem, stuggle, sleep,
  laughter, surprise "wow!", surprise "Ah! / Opps", Surprise "Oh!", Greeting "Yo!", Displeased "Hmph!",
  Confirm "Hmm", Agree "Uh-Huh", Ask "Ah?", Ask "Oh?", Ask Eh?", Ask "Um?". […] I suggest we just
  generate the neutral one using API, then let the prompt do the expressions."
- **Adopted:**
  - each speaker has **one neutral Botnoi reference**;
  - the Pika prompt carries each line's expression and delivery;
  - this supersedes "D2 revised"'s per-emotion variants and V3R-3's variant selection.
  - Master SPEC v0.4.5 §6, phase B v0.3 §2.2/§4/O-B3.
- **Evidence:** T031's S05 (grief) and S06 (anger) now run from the neutral references, so they test this
  approach directly. MA12's ≥80% pilot criterion and its split-coverage contingency are unchanged.
- **Open, API vs Studio:** the public API serves only V1/V2. V4 is Studio-only (11 Nov facts). "Generate
  via the API" therefore means V2 voices, generated automatically; Studio means V4, by hand, but only
  once per speaker now.
  - Orchestrator recommendation: have the Thai listener compare one voice's V2 (API) and V4 (Studio)
    neutral clip.
  - Automate with the API if V2 is good enough; otherwise keep the one manual Studio upload per speaker.
  - Decide before phase C.
- **T031 voice references (operator, 12 Nov):** both made in Studio, so V4:
  - `media/samples/drama-box-t031-refs/voices/A-NEUTRAL.wav`: 5.96 s, 24 kHz mono, sha256 `87fc4c40…`;
  - `B-NEUTRAL.wav`: 8.60 s, sha256 `b11a0101…`.
  - **Voices (operator): A = tee (ตี๋; API V1 39 / V2 76), B = meow (เหมียว; V1 42 / V2 60; the operator
    wrote "mewow").** Both are Botnoi's own voices, so the O-11 `OPERATOR_ATTESTED` basis covers them.

## T031 run-readiness (operator, 12 Nov 14:30Z)

- The orchestrator's paid-run fact map (`t031-benchmark/paid-run-factmap.md`) found the paid path can't run a real
  model yet:
  - no weight provisioning on the pod;
  - no live `/object_info` capture for the seal;
  - no authoring tools for run documents and registry rows;
  - no timing capture.
- **Operator: "1. Yes" (build a run-readiness package now; spec tonight) and "2. Approved"** (the one short live-capture
  pod's cost is counted **inside the $8 benchmark envelope**; total new exposure stays ≤ $8).
- This is not the sign-off of the paid run: that remains a separate explicit approval of the concrete authorization.

## Opus spec reviews: scope cuts and decisions (operator, 18 Nov)

The operator took every recommended option in `opus-review-phase-F.md`, `opus-review-phase-E.md`
and `opus-review-phase-G.md`. Each phase's v0.5 job applies these rulings together with that
review's BLOCKING and SHOULD findings.

**Phase F**
- **OF-14 (a):** no `release` lane.
  - Submit, poll, reconcile and `deliver_captions` run on `publication`.
  - `teaser_cut` and `rebuild_dated` run on `production`.
- **OF-15 (a):** corrective posts are deferred until after the first pilot. That covers F-7, §8.3
  and carriers 9001+. The operator corrects a published CTA by hand. SPEC-v3 §15 records the
  deferral.
- **OF-16 (a):** the season-extension flow moves to post-pilot package F11, which owns V3-AT-31.
  The carry-forward rule and F8's amendment fences (V3-AT-30) stay in F.
- **OF-17 (a):** keep `rebind_release_slot`, with OF-8's trigger mechanism.

**Phase E**
- **OE-5 (a):** the end card burned into the video is date-free: `NEXT_EPISODE`,
  `CONFIRMED_CONTINUATION` or `FINALE_FOLLOW`.
  - Air times live only in F's metadata CTA.
  - The calendar→CTA edge and the calendar fence on E jobs are dropped.
  - **This deviates from SPEC-v3 §4.7 ("next air time").** The E v0.5 job amends §4.7's
    end-card wording to match.
- **OE-11 (a):** the pilot uses only the season's SFX library.
  - Dropped: `edit_v3.sfx_fill`, E-T9 and E6's money critique.
  - An uncovered SFX need is recorded as `unfilled` proposal metadata.
  - That makes OE-8's `sfx_fill` half moot. OE-8's "`edit` owns no budget category" half still
    applies.
  - A card covers `sfx_fill` after pilot P1.
- **OE-12 (a):** overlapping utterances merge into one caption cue, and ED6 is dropped.
- **OE-13 (a):** the recap binding stays as specified for the pilot. Revisit it with P1
  throughput data.
- **OE-9:** the SHOULD fix applies. The optional pre-approval cut is not taken.

**Phase G**
- **OG-9 (b):** drop the omitted-intent seed. A restored deployment boots with every provider
  switch off, and the operator re-enables them after recording the reconcile in `RestoreProofV3`.
- **OG-10 (b):** the nightly proof restores and verifies only. It starts no worker, scheduler or
  sender.
- **OG-11 (b):** `LiveClaimV3` and `record_live_claim` are deferred to the O-G9 extension or the
  first production LAUNCH.
- **OG-14 (a):** the calibration is the reduced cast's initial batch, bounded by
  `approve_setup_budget`.
- **OG-15 (a):** G closes when AT-17 passes. SPEC-v3 §16.3's throughput row is recorded
  UNMEASURED, and a Mission Control card reads it from the first two production weeks.

**Cross-phase follow-ups** for the B and C reviews (22 Nov) and the D spec:
- **OF-3:** B's numbering refuses 9000 and above. C, D and E work selection excludes carriers.
- **OE-2:** D owns RENDERING→EDITING (ED7).
- **OG-3:** C's O-C4 provisional-price exception (GD5), built in C3.

**Phase C** (operator, 19 Nov, on `opus-review-phase-C.md`)
- **OC-O1 (B):** store O-11 verbatim, with no territory text. `territories` is a separate field
  set to the release markets (`TH`). Remove "; territories WORLDWIDE" from the verbatim string.
- **OC-C2 (A):** C3 builds **Drama-local** recovery admission (under flock, Drama's own
  `provider_operations` reconcile to terminal or `NOT_FOUND` before any new Drama submit). ARISA
  keeps flock only, and an ARISA-side protocol becomes a card. C-T6 kills a Drama holder only.
  This supersedes Codex's PC5-2. Operator's reason: Nano Banana runs on free credits, so an
  overlap costs no money.
- **OC-C4 (A):** for the pilot, load `botnoi-api-speakers-2026-11-11.csv` once through the
  operator-CSV import path (`source` = `api_v1`/`api_v2`, taken from its `source` column;
  `last_verified = 2026-11-11`). CD6 and the `botnoi_refresh` job become a card. This narrows the
  "D2 update" for the pilot: the API stays a named source, captured once.
- **OC-C1 (keep, B):** C9b season-2 import stays in C.
- **OC-C3 (keep, B):** the adopt-at-insert helper stays in C9.
- **OC-O2:** answered by the three rulings above.

## Production failure controls (operator, 19 Nov)

The operator read two write-ups of unattended AI video production and asked for their lessons to
be built into phase D from the start, not filed as cards. The write-ups:
- goldrushcomputing.com/en/blog/unattended-batch-production: 100 Shorts produced unattended, with
  next-morning bulk review;
- mindstudio.ai/blog/ai-video-generation-system-multi-agent-workflows: a parallel multi-agent
  catalogue-to-video pipeline.

Rulings (SPEC-v3 v0.4.7 §4.6.1, R-6.5–R-6.8, V3-AT-35–38):
- **Root-cause ladder (R-6.5).** A reviewer's guess at the failing stage is not adopted. Goldrush's
  `redo_from` column failed:
  - a ripple blamed on video came from the still-image prompt, after 5 useless re-renders;
  - 3 of 4 later "video-only" issues came from the image prompt.

  Their fix is adopted instead. The reviewer records the symptom and `where_visible`, and the
  pipeline diagnoses: prompt, then still, then render.
- **Systemic-failure stop (R-6.6).** Goldrush stops the whole batch on any failure, because most
  failures are systemic. MindStudio parks failed items and keeps going. Both are adopted, split by
  failure class: systemic classes stop paid work in their scope, and one shot's own failure parks
  only that shot. The operator stop file covers D's lanes now. The other paid workers are O-13.
- **Structural-motion check (R-6.7), flag only.** Optical flow caught warping pillars and
  floorboards. But the agent misread it twice:
  - it recommended dropping a clip whose red band was water running off a roof;
  - it removed the floorboards to pass the metric, so the gate lost its beam.

  So it flags for Gate 2, never fixes by itself, and every prompt or keyframe fix is re-checked
  against the shot's required elements.
- **One failure log (R-6.8).** Checked 19 Nov:
  - clip and Gate 2 failures are fully logged in `qa_findings`;
  - keyframe verdicts are only in `domain_events`;
  - C puts candidate-image findings on the candidate.

  One read-only view joins the three, and the stop and the ladder read from it.
- **Already covered, no change:** Drama Box already matches the write-ups on these:
  - no mid-run human checks; Gate 2 reviews finished episodes;
  - each LLM call runs isolated;
  - checks run before generation;
  - job IDs are idempotent;
  - the outbox has a dead-letter queue;
  - calendar-bound publishing.
- **Deliberately different:** MindStudio's automatic fallback to a second model is not adopted. The
  "no silent provider fallback" rule stands (SPEC-v3 §10.1).
- **Not adopted now:** Goldrush's rules file, where each correction is added with its reason. It
  would conflict with the repair rule that "ambiguous local comments do not become global
  preferences" (`SPEC.md`, the V2 spec) unless the operator approves each rule. Left for a later
  decision.

## Phase B: Opus review rulings (operator, 22 Nov)

From `opus-review-phase-B.md` (22 Nov, SOUND WITH FIXES: 4 BLOCKING, 8 SHOULD, 4 CUT, 1 OPERATOR). B v0.7 applies these
rulings together with every BLOCKING and SHOULD finding. No further Codex round on the spec (round budget).
- **OB-12 (a):** the season-extension branch moves to post-pilot package **B7**, built with F11. B keeps `ExtensionSeamV3`:
  written with the bible, revised and bound at STORY LOCK. That is the master's B row "extension seam". Dropped from B:
  B-T11, migration B-5, B5 §5, the extension branch of B5's handler, and `create_extension`. SPEC-v3 §15's post-pilot
  deferral paragraph records B7 beside F11.
- **OB-13 (a):** the standalone `edit_tier` command is cut. Tiers are edited only through a `TIER`-targeted STORY LOCK
  Revise (PB-5 entry (b)). B-T9's refused-demotion clause moves to B-T10. D3 and the §9 `edit_tier` row are dropped.
- **OB-14 (a):** `replace_v3_intake` is cut to post-pilot. A fresh idea is a new `submit_v3_intake`, which makes a new
  season. `reopen_v3_gate` stays. The displayed round never resets.
- **OB-15 (b): KEEP** the LLM episode critic (switchable, default off), as specced.
- **OB-16 (a):** B-T5 uses a restricted DB role, negative controls, and forbidden tables asserted empty through the
  fixture connection. The SQL statement-capture clause is dropped.
- **Branch (operator, 22 Nov):** once the A6c merge and the K4 lockfix ship, `feat/v3-integrate2` merges into
  `feat/microdrama-m0-m4` and is pushed to origin. Phase B builds from that head.

## T031 paid run (operator, 23 Nov)

- **Approved and go** (operator, 23 Nov ~00:30Z): run the paid T031 Pika H3 Flex benchmark under the existing $8.00 cap,
  on one secure-cloud A40 (read at 00:40Z: $0.59/h, stock MEDIUM). The orchestrator runs the operator steps of
  `T031-run-readiness-spec.md` §7 (quote, sign-off, `execute`), except **Pass A**, which stays the operator's.
- **Billing evidence (runbook steps 14, 17, 19):** use the RunPod billing data that the RunPod MCP serves
  (`list-pod-billing`, per pod, hourly buckets), saved as a JSON evidence file, instead of a console capture. Pass it to
  `tools/t031_billing_verify.py --source CONSOLE --reason "RunPod billing API (MCP list-pod-billing), operator ruling
  23 Nov"`. Only the file's sha256 is stored.
- **Run log (orchestrator, 23 Nov 01:00–01:25Z):**
  - Migration `0026_t031_benchmark_experiments.sql` (additive: 10 `benchmark_*` tables) was applied to the canary
    cluster on the operator's "apply the migration". Pre-migration dump: `/root/.secrets/drama-box/t031-run/canary-pre-0026.dump`.
  - `prepare` and `seal` OK. Quote from the RunPod catalog read: $0.59/h → 590,400 µUSD/h, a 90-min window. Preflight
    PASS. Authorization signed as a byte copy of the draft, sha256 `76e19abf…`.
  - The first `execute` was refused at admission (`BUDGET_EXHAUSTED`, no pod). Cause: R5d `register` seeds the benchmark
    account like the canary, with all 9,000,000 µUSD in `GPU_GENERATION` and 0 in `CPU_STORAGE_TRANSFER` and
    `RECOVERY_HEADROOM`. The benchmark admission also reserves storage. Fix through `BudgetService.transfer`, audited
    in `budget_transfers`: GPU → storage 2,000,000 and GPU → recovery 1,000,000. Card: R5d register must seed the
    benchmark split.
  - The screen phase started at 01:23Z (`SCREEN_RUNNING`, hold 2,895,440 µUSD).
  - **Screen run 1 FAILED** (01:30:54Z, experiment `24ff8cbc…`). The pod booted (provision 186 s, cold start 458 s), then the
    CLI's masked `OSError/ValueError` branch fired ("invalid or unavailable local input") before any sample was submitted.
    Cleanup VERIFIED, RunPod lists no pods, GPU time 464.7 s (about $0.08). The hold of 2,895,440 µUSD settles at
    provider finality. The experiment is terminal, so a re-run needs a fresh experiment id. Root cause + fix: ai-chain
    `dramabox-t031-fix4` (`t031-benchmark/t031-fix4-build-brief.md`).

### v3-m0m4 verify: load-flake waiver (operator, 23 Nov 06:15Z)

The `dramabox-v3-m0m4` chain stopped at verify (06:06Z): `make check` had 4 integration reds in a 55-min run under load
33–37: `llm_gateway/test_gateway_recovery.py::test_shim_killed_without_a_result_is_unknown_and_never_relaunched`,
`pipeline/test_scheduler_driven_path.py::test_scheduler_and_workers_drive_release_with_only_the_two_gates`,
`v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire[after-intent-SWEEP_RUNNING]`
and `[after-effect-SWEEP_DONE]`. The same cases pass in isolation at `c52c9e9` (5 passed, 179 s, load 38), and the
builder's full `make check` passed 958 integration tests. **Ruling: waive (load flakes) and resume to review.** Verify is
marked `load_waived` in the chain state. The post-fix AT-8 waiver is re-armed. Card: the load-sensitive tests.

### T031 re-run prep (orchestrator, 23 Nov 15:35–15:55Z)

- **fix4 accepted** (`be24056`, chain SHIP; 1 BLOCKING redaction finding fixed + checked). Root cause of screen run 1:
  `register` seeded the benchmark episode as number 2 with no identity lock → `RenderRequest` IMP-01 `ValidationError`
  in `_claim_sample` after the pod was ready. NEEDS RULING 1 (episode renumber UPDATE) → **applied** under the
  operator's "approved and go": `episodes b1e8e37b…` 2 → 1 (guarded single-row txn; season had no episode 1). NEEDS
  RULING 2 (debug log redacts only secret shapes) → accepted as stated. Card candidates: AT-3 bypasses composed
  admission; IMP-01 pre-pod check; 300 s pytest timeout under load.
- Paid run code = the fix4 worktree (`.scratch/t031-fix4`, migrations head 0026 = paid DB), not the main checkout
  (`c52c9e9` carries v3 migrations). Env: `.scratch/orchestrator-scripts/t031-env-fix4.sh`.
- Old pod `64gt4hb1sdjnoz` billing via MCP list-pod-billing: 01:00–02:00Z bucket, total $0.0765027 (GPU 0.0753453,
  disk 0.0011574); evidence `$RUN/billing-screen-64gt4hb1sdjnoz.json`. `sweep` on the old experiment ingested nothing
  (no `runpod_billing_buckets` row for the pod); finality left until preflight names it as a blocker.
- `register` replayed. New experiment `cbbc3794-c779-425c-99a1-4484fcb5edb9`, documents in `$RUN/exp2/`. **`prepare`
  aliased it to the FAILED experiment:** the repository dedupes on `(episode, plan hash without experiment_id)` and
  `author` hardcodes `experiment_nonce`. Nothing was written. Flash build `t031-nonce` adds `author --experiment-nonce`.
- **Nonce fix** `810895d` (Flash, 23/23 targeted tests, re-run by the orchestrator). Re-authored with
  `--experiment-nonce t031-benchmark-2026-11-rerun2`: `prepare` → PREPARED, `seal` OK, `verify` PASS (ready, no reasons).
  A40 SECURE stock NONE at 15:51Z, so the screen driver `t031-screen2` waits on a read-only RunPod GraphQL stock check,
  then quotes, verifies, signs by byte copy (draft sha `668a98e5…`) and executes. Stock Low at 15:53Z, $0.59/h → 590400.
- **Execute 1 refused at admission** (15:53Z, no pod): `BUDGET_EXHAUSTED` because the FAILED experiment 24ff8cbc still
  reserves all 2,000,000 storage + 895,440 GPU until provider finality (its sweep ingested no billing). Remedy:
  `BudgetService.transfer` GPU → CPU_STORAGE_TRANSFER 2,000,000 (audited row in `budget_transfers`; account total
  unchanged at 9,000,000; reverse after 24ff8cbc finalizes). Execute 2 started 15:55Z.
- **Screen run 2 FAILED** (15:55–15:59Z, experiment `cbbc3794…`): the pod booted (gpu_ms 283,600, about $0.05), then
  `NOT_FOUND: preset is not mapped to a workflow template (T014 registry)` (`comfy_jobs.py:508`). Cleanup VERIFIED,
  RunPod lists no pods. Second data defect found only after a paid boot, because the offline suites seed their own
  fixtures, not register's rows. **Ruling (orchestrator): no more paid boots until a rehearsal passes.** Chain
  `dramabox-t031-fix5` (L, base `810895d`): P1 T014 mapping, P2 pre-pod claim check, P3 `tools/t031_rehearse.py` (a
  copy of the paid DB → the composed path with fake providers to SCREEN_REVIEW), P4 billing finality for FAILED pods.
  Two holds of 2,895,440 each are open until P4.
- **B1 fix round resized L → M (operator, 23 Nov 17:20Z):** "GLM is at 29%, do not waste its quota because of the
  ai-chain/route rule. Adjust if needed." Admission booked an L job at 49% of the window (35 Mtok × 1.4 %/Mtok) and
  refused at a projected 99.9%. An M job (16.8%) was admitted at a projected 68.6%. `chains/b1.toml` now has `size = "M"`. The
  waiting runner was stopped (state non-terminal) and resumed in unit `b1-resume`, and the fix step started 17:23Z.
  Calibration note: fix5 had used about 60 Mtok while the meter read 25–29%. That is about 0.5 %/Mtok against 1.4 configured, one data point.

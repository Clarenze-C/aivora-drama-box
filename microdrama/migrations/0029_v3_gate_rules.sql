-- 0029 (A1 §2.2): version-aware approval gate rules.
--
-- The five 0002 gate/entity/action/feedback CHECKs are dropped and reproduced by one
-- BEFORE INSERT constraint trigger that resolves the entity's workflow version through
-- seasons.workflow_version (0028). The V1 branch reproduces each dropped rule EXACTLY
-- -- same SQLSTATE (23514), same constraint name, same primary message (N1R-11) --
-- with the original scope equivalence evaluated first so legacy failure precedence is
-- preserved for the new gate values on both entity types (N1R3-5). The V3 branch
-- admits the four new gates (STORY_LOCK, CAST_LOCK, TEASER_FINAL, LAUNCH) beside the
-- two existing ones with Approve/Revise/Reject on every gate, gate-specific feedback
-- rules (Gate 2 unchanged in both versions; V3 season gates carry season revision
-- notes, never feedback) and the expanded season-gate scope set under new constraint
-- names. The action/entity_type column CHECKs (0002:185-186) and every 0007-0021
-- approval guard stay unchanged; approval_events_one_per_revision is restructured by
-- 0030, not here.

DO $$ BEGIN
  ALTER TABLE approval_events DROP CONSTRAINT approval_events_gate_type_check;
  ALTER TABLE approval_events DROP CONSTRAINT approval_events_check;
  ALTER TABLE approval_events DROP CONSTRAINT approval_events_check1;
  ALTER TABLE approval_events DROP CONSTRAINT approval_events_check2;
  ALTER TABLE approval_events DROP CONSTRAINT approval_events_check3;
END $$;

-- N1-1: two distinct parameter names; entity type and id travel together.
CREATE FUNCTION md_season_version_of(p_entity_type text, p_entity_id uuid) RETURNS text
LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN p_entity_type = 'season'
    THEN (SELECT workflow_version FROM seasons WHERE id = p_entity_id)
    ELSE (SELECT s.workflow_version FROM episodes e JOIN seasons s ON s.id = e.season_id
           WHERE e.id = p_entity_id) END $$;

CREATE FUNCTION md_approval_gate_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v text; season_gate boolean; bound boolean;
BEGIN
  v := md_season_version_of(NEW.entity_type, NEW.entity_id);
  bound := NEW.gate_type = 'EPISODE_FINAL' AND NEW.action = 'APPROVE'
           AND NOT (jsonb_array_length(NEW.media_hashes) > 0
                    AND NEW.management_policy_hash IS NOT NULL AND NEW.release_scope_hash IS NOT NULL);
  IF v = 'v1' OR v IS NULL THEN
    -- V1 rules reproduced EXACTLY (0002:184,200,201,202-204,205), each raise emitting the
    -- dropped CHECK's original SQLSTATE, constraint name and primary message (N1R-11).
    -- N1R3-5: scope compatibility is evaluated with the ORIGINAL 0002:200 equivalence
    -- ((gate_type = 'SEASON_CONCEPT') = (entity_type = 'season')) and FIRST, preserving
    -- legacy failure precedence -- a new gate value on a season entity fails
    -- approval_events_check (0002:200: (false) = (true) is false), while on an episode
    -- entity the original scope rule passes ((false) = (false)) and the gate-type
    -- membership raise (0002:184) reports instead. The expanded season-gate set exists
    -- only in the V3 branch below.
    IF (NEW.gate_type = 'SEASON_CONCEPT') <> (NEW.entity_type = 'season') THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_check'; END IF;
    IF NEW.gate_type NOT IN ('SEASON_CONCEPT','EPISODE_FINAL') THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_gate_type_check"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_gate_type_check'; END IF;
    IF NEW.gate_type = 'SEASON_CONCEPT' AND NEW.action NOT IN ('APPROVE','REJECT') THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check1"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_check1'; END IF;
    IF bound THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check2"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_check2'; END IF;
    IF NEW.action = 'REVISE' AND jsonb_array_length(NEW.feedback) = 0 THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check3"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_check3'; END IF;
  ELSIF v = 'v3' THEN
    IF NEW.gate_type NOT IN ('SEASON_CONCEPT','STORY_LOCK','CAST_LOCK','TEASER_FINAL','LAUNCH',
                             'EPISODE_FINAL') THEN
      RAISE EXCEPTION 'gate_type not admitted for v3'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_gate_type'; END IF;
    -- N1R3-5: the expanded season-gate set applies to V3 ONLY (new constraint name; V1
    -- diagnostics are untouched by it).
    season_gate := NEW.gate_type IN ('SEASON_CONCEPT','STORY_LOCK','CAST_LOCK','TEASER_FINAL','LAUNCH');
    IF season_gate <> (NEW.entity_type = 'season') THEN
      RAISE EXCEPTION 'v3 gate scope does not match entity type'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_scope'; END IF;
    -- N1-2: feedback validation branches by gate (spec §2.3).
    IF NEW.gate_type = 'EPISODE_FINAL' THEN
      -- Gate 2 keeps its timecoded feedback rules in BOTH versions, unchanged -- including
      -- the original constraint name for the verbatim-V1 rule (N1R-11).
      IF NEW.action = 'REVISE' AND jsonb_array_length(NEW.feedback) = 0 THEN
        RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check3"'
          USING ERRCODE='check_violation', CONSTRAINT='approval_events_check3'; END IF;
      IF NEW.action <> 'REVISE' AND jsonb_array_length(NEW.feedback) > 0 THEN
        RAISE EXCEPTION 'feedback only with revise'
          USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_feedback_revise_only'; END IF;
    ELSE
      -- V3 season gates: Revise carries season revision notes, never feedback.
      IF NEW.action = 'REVISE' AND jsonb_array_length(NEW.feedback) > 0 THEN
        RAISE EXCEPTION 'v3 season revise uses season_revision_notes, not feedback'
          USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_season_revise_notes'; END IF;
      IF NEW.action <> 'REVISE' AND jsonb_array_length(NEW.feedback) > 0 THEN
        RAISE EXCEPTION 'feedback only with revise'
          USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_feedback_revise_only'; END IF;
    END IF;
    IF bound THEN
      RAISE EXCEPTION 'new row for relation "approval_events" violates check constraint "approval_events_check2"'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_check2'; END IF;
  ELSE RAISE EXCEPTION 'unknown workflow version'
    USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_unknown_version';
  END IF;
  RETURN NEW;
END $$;
-- A1V-7: BEFORE INSERT triggers fire alphabetically, so this replacement must
-- sort AFTER every retained guard (approval_events_gate2_manifest 0021,
-- approval_events_gate2_package 0008, approval_events_human_session 0002) — the
-- 'v3_' segment guarantees it. A combined-invalid V1 row (e.g. a REVISE with an
-- expired session) then keeps the 0027 diagnostic: the human guard's 42501, never
-- this trigger's CHECK message.
CREATE TRIGGER approval_events_v3_gate_rules BEFORE INSERT ON approval_events
  FOR EACH ROW EXECUTE FUNCTION md_approval_gate_rules();

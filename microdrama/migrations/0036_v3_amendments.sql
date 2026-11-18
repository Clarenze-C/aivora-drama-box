-- 0036 (A4 §1): content amendments and approval supersession (spec §7.2–7.3; master §12.6,
-- phase A's part only — the coordinator, not F's integration).
--
-- Two append-only tables, no other change. `amendments` is one row per APPLIED amendment,
-- written only inside the apply transaction (plan is a pure computation; there is no
-- PROPOSED state to mutate). `approval_supersessions` is the only form an approval's
-- authority ever ends in: the approval row itself is never touched (append-only), and the
-- authority readers (A4 §2.1) consult these rows through effective_approval /
-- approval_is_effective.
--
-- V1 is preserved by enforcement, not convention (phase-A §1):
--  * a supersession requires its approval to carry a V3 decision identity
--    (activation_id IS NOT NULL — 0030's workflow-resolved partition), so a V1 approval
--    can NEVER be superseded by any writer, including direct SQL;
--  * an amendments row requires the season at workflow v3, a live human owner session
--    bound to that season by season_owners, and a legal §6.1 rewind target when present.
--
-- No md_apply_* function-only boundary (A2 0034 has one because all its effects are
-- SQL-side): the amendment apply spans cancel_in and publishing rows in Python, so a SQL
-- function cannot own the whole write set. The guard pair below is the boundary, and the
-- A-T16 A4 part asserts the direct-SQL refusals.

CREATE TABLE amendments (
  id                      uuid PRIMARY KEY,
  schema_version          text NOT NULL DEFAULT '1.0',
  season_id               uuid NOT NULL REFERENCES seasons(id),
  episode_id              uuid REFERENCES episodes(id),
  extension_id            uuid REFERENCES season_extensions(id),
  CHECK (episode_id IS NULL OR extension_id IS NULL),   -- one scope per amendment
  trigger_kind            text NOT NULL CHECK (trigger_kind IN ('OPERATOR','GATE_REVISION')),
                           -- phase A writes OPERATOR; GATE_REVISION is F's Revise-driven
                           -- trigger, reserved now so F needs no new value
  trigger_ref             text CHECK (trigger_ref IS NULL OR trigger_ref <> ''),
  reason                  text NOT NULL CHECK (length(reason) BETWEEN 1 AND 2000),
                           -- operator prose; deliberately NOT part of impact_sha256
  changed_roots           jsonb NOT NULL CHECK (jsonb_typeof(changed_roots) = 'array'
                           AND jsonb_array_length(changed_roots) > 0),
  closure                 jsonb NOT NULL CHECK (jsonb_typeof(closure) = 'object'),
  cost_estimate           jsonb NOT NULL CHECK (jsonb_typeof(cost_estimate) = 'object'),
  impact_sha256           text NOT NULL CHECK (impact_sha256 ~ '^[0-9a-f]{64}$'),
  scope_revision          integer NOT NULL CHECK (scope_revision >= 0),
  scope_content_revision  integer NOT NULL CHECK (scope_content_revision >= 0),
  rewind_to               text,
                           -- NULL = a pure supersession amendment; otherwise a legal
                           -- §6.1 backward target for the scope (validated by the
                           -- v3_only guard below, value set closed)
  confirmed_by_owner_id   uuid NOT NULL REFERENCES owners(id),
  confirmed_session_id    uuid NOT NULL REFERENCES human_sessions(id),
  applied_at              timestamptz NOT NULL DEFAULT now(),
  created_at              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX amendments_season_idx ON amendments (season_id, applied_at);
CREATE TRIGGER amendments_append_only BEFORE UPDATE OR DELETE ON amendments
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- 1. Human-session + season ownership (0002:215 / 0034:104 pattern): the confirming
--    session is live, belongs to the recorded owner, and season_owners binds that owner
--    to the amended season. Audit time is server time, never caller-supplied.
CREATE FUNCTION md_amendment_requires_human_session() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  s record;
BEGIN
  NEW.applied_at := clock_timestamp();
  SELECT hs.owner_id, hs.expires_at, hs.revoked_at, o.active
    INTO s
    FROM human_sessions hs JOIN owners o ON o.id = hs.owner_id
   WHERE hs.id = NEW.confirmed_session_id;
  IF NOT FOUND OR s.owner_id <> NEW.confirmed_by_owner_id OR NOT s.active
     OR s.revoked_at IS NOT NULL OR s.expires_at <= clock_timestamp() THEN
    RAISE EXCEPTION 'amendments require a live human owner session'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM season_owners so
                  WHERE so.season_id = NEW.season_id
                    AND so.owner_id = NEW.confirmed_by_owner_id) THEN
    RAISE EXCEPTION 'amendments require the actor to own the amended season'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER amendment_requires_human_session BEFORE INSERT ON amendments
  FOR EACH ROW EXECUTE FUNCTION md_amendment_requires_human_session();

-- 2. V3-only, scope coherence and the closed rewind-target set (A3 §6.1). Immediate
--    (BEFORE INSERT): the amendment row is complete at insert — nothing later in the
--    apply transaction settles it — so every writer, including direct SQL, is refused
--    at the statement, not at commit.
CREATE FUNCTION md_amendment_v3_only() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  v text;
  episode_season uuid;
  extension_season uuid;
BEGIN
  v := md_season_version_of('season', NEW.season_id);
  IF v IS NULL THEN
    RAISE EXCEPTION 'amendment references a missing season' USING ERRCODE='foreign_key_violation';
  END IF;
  IF v <> 'v3' THEN
    RAISE EXCEPTION 'amendments exist only for v3 seasons' USING ERRCODE='check_violation';
  END IF;
  IF NEW.episode_id IS NOT NULL THEN
    episode_season := (SELECT season_id FROM episodes WHERE id = NEW.episode_id);
    IF episode_season IS NULL OR episode_season <> NEW.season_id THEN
      RAISE EXCEPTION 'amendment episode does not belong to the amended season'
        USING ERRCODE='check_violation';
    END IF;
  END IF;
  IF NEW.extension_id IS NOT NULL THEN
    extension_season := (SELECT season_id FROM season_extensions WHERE id = NEW.extension_id);
    IF extension_season IS NULL OR extension_season <> NEW.season_id THEN
      RAISE EXCEPTION 'amendment extension does not belong to the amended season'
        USING ERRCODE='check_violation';
    END IF;
  END IF;
  IF NEW.rewind_to IS NOT NULL THEN
    -- the closed §6.1 backward-target set, by scope shape
    IF NEW.episode_id IS NOT NULL THEN
      IF NEW.rewind_to NOT IN ('DRAFTING','EDITING','RENDERING','DIRECTED','PLANNED',
                               'SCHEDULED','UNSCHEDULED') THEN
        RAISE EXCEPTION 'amendment rewind target is not a legal backward edge'
          USING ERRCODE='check_violation';
      END IF;
    ELSE
      -- season and extension scopes share the season planning chain
      IF NEW.rewind_to NOT IN ('CASTING','STORY_LOCKED','PLANNED','BIBLE','LOCKED','PROPOSED',
                               'IDEA','CALENDAR_PROPOSED','NOT_SCHEDULED') THEN
        RAISE EXCEPTION 'amendment rewind target is not a legal backward edge'
          USING ERRCODE='check_violation';
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER amendment_v3_only BEFORE INSERT ON amendments
  FOR EACH ROW EXECUTE FUNCTION md_amendment_v3_only();

-- 3. Supersession: append-only, one per approval ever, V3-identity-only, in-scope.
CREATE TABLE approval_supersessions (
  id                 uuid PRIMARY KEY,
  schema_version     text NOT NULL DEFAULT '1.0',
  approval_event_id  uuid NOT NULL REFERENCES approval_events(id),
  amendment_id       uuid NOT NULL REFERENCES amendments(id),
  created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX approval_supersessions_one_per_approval
  ON approval_supersessions (approval_event_id);
CREATE INDEX approval_supersessions_amendment_idx ON approval_supersessions (amendment_id);
CREATE TRIGGER approval_supersessions_append_only BEFORE UPDATE OR DELETE
  ON approval_supersessions
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- The superseded approval must be a V3 decision (activation identity) whose scope
-- resolves inside the amendment's season: a season-gate approval of this season, or an
-- EPISODE_FINAL approval of one of its episodes. A V1 approval (activation_id IS NULL)
-- can never pass — V1 approvals are never superseded, by any writer.
CREATE FUNCTION md_supersession_v3_only() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  a record;
  amendment_season uuid;
  ok boolean;
BEGIN
  SELECT am.season_id INTO amendment_season FROM amendments am WHERE am.id = NEW.amendment_id;
  IF amendment_season IS NULL THEN
    RAISE EXCEPTION 'supersession references a missing amendment'
      USING ERRCODE='foreign_key_violation';
  END IF;
  SELECT ae.entity_type, ae.entity_id, ae.activation_id INTO a
    FROM approval_events ae WHERE ae.id = NEW.approval_event_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'supersession references a missing approval'
      USING ERRCODE='foreign_key_violation';
  END IF;
  IF a.activation_id IS NULL THEN
    RAISE EXCEPTION 'a v1 approval can never be superseded'
      USING ERRCODE='check_violation', CONSTRAINT='approval_supersessions_v3_only';
  END IF;
  ok := (a.entity_type = 'season' AND a.entity_id = amendment_season)
        OR (a.entity_type = 'episode' AND EXISTS (
              SELECT 1 FROM episodes e WHERE e.id = a.entity_id
                AND e.season_id = amendment_season));
  IF NOT ok THEN
    RAISE EXCEPTION 'superseded approval is outside the amendment''s season'
      USING ERRCODE='check_violation', CONSTRAINT='approval_supersessions_v3_only';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER approval_supersessions_v3_only BEFORE INSERT
  ON approval_supersessions
  FOR EACH ROW EXECUTE FUNCTION md_supersession_v3_only();

-- 0026-style DO loop: statement TRUNCATE refusal + the integer-numbers guard; the
-- catalog tests then cover both tables automatically.
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['amendments','approval_supersessions'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

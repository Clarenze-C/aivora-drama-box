-- 0030 (A1 §2.3): tracks, gate activations, activation events, season revision
-- notes, and the V3 approval-decision identity.
--
-- Order inside this one migration transaction matters: the six tables exist before
-- the approval identity columns reference them; approval_events_one_per_revision is
-- restructured atomically with the identity columns so no window exists in which any
-- row is unconstrained (N1R-3); the deferred V3-revise-notes trigger is installed
-- HERE, after season_revision_notes exists (N1-1: an intermediate 0029-only
-- deployment stays writable). Gate activations are immutable facts (N1-5): openness
-- is derived from gate_activation_events, supersession is an appended SUPERSEDED
-- event with an optional successor link, and nothing is ever updated or deleted.

CREATE TABLE season_tracks (
  id               uuid PRIMARY KEY,
  schema_version   text NOT NULL DEFAULT '1.0',
  season_id        uuid NOT NULL UNIQUE REFERENCES seasons(id),
  planning_state   text NOT NULL CHECK (planning_state IN ('IDEA','PROPOSED','LOCKED','BIBLE','PLANNED',
                                   'STORY_LOCKED','CASTING','CAST_LOCKED')),
  release_state    text NOT NULL CHECK (release_state IN ('NOT_SCHEDULED','CALENDAR_PROPOSED',
                                   'LAUNCH_APPROVED','RELEASING','COMPLETE')),
  content_revision integer NOT NULL DEFAULT 0 CHECK (content_revision >= 0),  -- the amendment fence
  cancelled_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  revision         integer NOT NULL DEFAULT 0 CHECK (revision >= 0)
);
CREATE TRIGGER season_tracks_identity_immutable BEFORE UPDATE ON season_tracks
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('id','season_id','created_at');

CREATE TABLE episode_tracks (
  id               uuid PRIMARY KEY,
  schema_version   text NOT NULL DEFAULT '1.0',
  episode_id       uuid NOT NULL UNIQUE REFERENCES episodes(id),
  production_state text NOT NULL CHECK (production_state IN ('PLANNED','DIRECTED','RENDERING','EDITING',
                                   'DRAFTING','AWAITING_REVIEW','APPROVED')),
  release_state    text NOT NULL CHECK (release_state IN ('UNSCHEDULED','SCHEDULED','PUBLISHING',
                                   'PUBLISHED_VERIFIED')),
  content_revision integer NOT NULL DEFAULT 0 CHECK (content_revision >= 0),
  cancelled_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  revision         integer NOT NULL DEFAULT 0 CHECK (revision >= 0)
);
CREATE TRIGGER episode_tracks_identity_immutable BEFORE UPDATE ON episode_tracks
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('id','episode_id','created_at');

-- HELD/MISSED/PARTIAL stay per-destination on platform_posts (master §2.2, N43);
-- EXTENDING is derived (an open season_extensions row exists), never stored.
CREATE TABLE season_extensions (
  id               uuid PRIMARY KEY,
  schema_version   text NOT NULL DEFAULT '1.0',
  season_id        uuid NOT NULL REFERENCES seasons(id),
  planning_state   text NOT NULL CHECK (planning_state IN ('IDEA','PROPOSED','LOCKED','BIBLE','PLANNED',
                                   'STORY_LOCKED','CASTING','CAST_LOCKED')),
  episode_start    integer NOT NULL CHECK (episode_start >= 1),
  episode_end      integer NOT NULL CHECK (episode_end >= 1),
  content_revision integer NOT NULL DEFAULT 0 CHECK (content_revision >= 0),
  closed_at        timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  revision         integer NOT NULL DEFAULT 0 CHECK (revision >= 0),
  CHECK (episode_end >= episode_start)
);
CREATE UNIQUE INDEX season_extensions_one_open ON season_extensions (season_id) WHERE closed_at IS NULL;
CREATE TRIGGER season_extensions_identity_immutable BEFORE UPDATE ON season_extensions
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('id','season_id','episode_start','episode_end',
                                                     'created_at');

-- Gate activations are immutable facts (N1-5): no UPDATE, no DELETE; decisions and
-- supersessions append gate_activation_events rows; openness is derived.
CREATE TABLE gate_activations (
  id                uuid PRIMARY KEY,
  schema_version    text NOT NULL DEFAULT '1.0',
  gate_type         text NOT NULL CHECK (gate_type IN ('SEASON_CONCEPT','STORY_LOCK','CAST_LOCK',
                                   'TEASER_FINAL','LAUNCH','EPISODE_FINAL')),
  season_id         uuid NOT NULL REFERENCES seasons(id),
  episode_id        uuid REFERENCES episodes(id),
  extension_id      uuid REFERENCES season_extensions(id),          -- N1-16: extension identity
  binding_sha256    text NOT NULL CHECK (binding_sha256 ~ '^[0-9a-f]{64}$'),
  content_revision  integer NOT NULL CHECK (content_revision >= 0),
  decision_revision integer NOT NULL CHECK (decision_revision >= 0),
  opened_at         timestamptz NOT NULL DEFAULT now(),
  opened_by_job     uuid REFERENCES jobs(id),
  created_at        timestamptz NOT NULL DEFAULT now(),
  CHECK ((gate_type = 'EPISODE_FINAL') = (episode_id IS NOT NULL)),
  CHECK (episode_id IS NULL OR extension_id IS NULL)
);
CREATE INDEX gate_activations_scope_idx ON gate_activations
  (gate_type, season_id, COALESCE(episode_id, '00000000-0000-0000-0000-000000000000'::uuid),
   COALESCE(extension_id, '00000000-0000-0000-0000-000000000000'::uuid));
CREATE TRIGGER gate_activations_append_only BEFORE UPDATE OR DELETE ON gate_activations
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- A1V2-1: terminal facts carry a persisted monotonic sequence allocated under the
-- scope lock (every writer holds the scope's track row FOR UPDATE when it appends,
-- §6), so seq order is real write order. created_at alone cannot order them: it
-- defaults to the TRANSACTION-START now(), so a superseding transaction that
-- started earlier but superseded AFTER an APPROVE sorted its SUPERSEDED fact before
-- the DECIDED one, and equal timestamps fell to the random-UUID tiebreak — a
-- superseded approval kept authorising the standalone gate edge.
CREATE SEQUENCE md_gate_activation_events_seq;

CREATE TABLE gate_activation_events (
  id                      uuid PRIMARY KEY,
  schema_version          text NOT NULL DEFAULT '1.0',
  activation_id           uuid NOT NULL REFERENCES gate_activations(id),
  kind                    text NOT NULL CHECK (kind IN ('DECIDED','SUPERSEDED')),
  approval_event_id       uuid REFERENCES approval_events(id),     -- required iff DECIDED
  successor_activation_id uuid REFERENCES gate_activations(id),    -- optional; SUPERSEDED only
  seq                     bigint NOT NULL DEFAULT nextval('md_gate_activation_events_seq'),
  created_at              timestamptz NOT NULL DEFAULT now(),
  CHECK ((kind = 'DECIDED') = (approval_event_id IS NOT NULL))
);
CREATE UNIQUE INDEX gate_activation_events_one_per_activation
  ON gate_activation_events (activation_id);
CREATE TRIGGER gate_activation_events_append_only BEFORE UPDATE OR DELETE ON gate_activation_events
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- V3 approval-decision identity (N1R-3): decision identity columns, the
-- workflow-resolved partition/linkage trigger, and the uniqueness restructure --
-- all in THIS transaction, so no window exists in which any row is unconstrained.
ALTER TABLE approval_events
  ADD COLUMN activation_id uuid REFERENCES gate_activations(id),
  ADD COLUMN extension_id  uuid REFERENCES season_extensions(id);

-- Partition discipline is workflow-resolved, never guessed from a nullable column
-- (N1R3-1): the workflow is resolved from the approval entity itself; V1 rows must
-- carry NULL activation_id AND NULL extension_id, V3 rows a non-NULL activation_id,
-- and the activation's workflow and complete season/episode/extension ancestry are
-- validated against the approval before either index partition accepts the row
-- (deferred: the DECIDED event and notes join the transaction).
CREATE FUNCTION md_v3_approval_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v text; a record;
BEGIN
  v := md_season_version_of(NEW.entity_type, NEW.entity_id);
  IF v = 'v1' OR v IS NULL THEN
    IF NEW.activation_id IS NOT NULL OR NEW.extension_id IS NOT NULL THEN
      RAISE EXCEPTION 'v1 approval cannot carry v3 decision identity'
        USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_identity'; END IF;
    RETURN NULL;
  END IF;
  IF NEW.activation_id IS NULL THEN
    RAISE EXCEPTION 'v3 approval requires its gate activation identity'
      USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_identity'; END IF;
  SELECT * INTO a FROM gate_activations WHERE id = NEW.activation_id;
  IF a.id IS NULL OR a.gate_type <> NEW.gate_type
     OR (a.gate_type = 'EPISODE_FINAL'
         AND (a.episode_id <> NEW.entity_id
              OR a.season_id <> (SELECT season_id FROM episodes WHERE id = NEW.entity_id)))
     OR (a.gate_type <> 'EPISODE_FINAL' AND a.season_id <> NEW.entity_id)
     OR a.extension_id IS DISTINCT FROM NEW.extension_id
     OR (NEW.extension_id IS NOT NULL
         AND a.season_id <> (SELECT season_id FROM season_extensions WHERE id = NEW.extension_id))
     OR a.decision_revision <> NEW.expected_revision THEN
    RAISE EXCEPTION 'approval does not match its activation scope'
      USING ERRCODE='check_violation', CONSTRAINT='approval_events_v3_identity'; END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER approval_events_v3_identity_trigger AFTER INSERT ON approval_events
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION md_v3_approval_identity();

-- Uniqueness: legacy rule preserved for V1; V3 keyed by full scope/revision and per
-- activation. Partitions are workflow-resolved by md_v3_approval_identity (N1R3-1) --
-- never by the nullable column alone. Dropping and recreating the legacy index inside
-- this transaction is not an edit of applied 0002 bytes.
DROP INDEX approval_events_one_per_revision;
CREATE UNIQUE INDEX approval_events_one_per_revision ON approval_events
  (gate_type, entity_id, expected_revision) WHERE activation_id IS NULL;
CREATE UNIQUE INDEX approval_events_v3_one_per_revision ON approval_events
  (gate_type, entity_id, COALESCE(extension_id,'00000000-0000-0000-0000-000000000000'::uuid),
   expected_revision) WHERE activation_id IS NOT NULL;
CREATE UNIQUE INDEX approval_events_one_decision_per_activation ON approval_events
  (activation_id) WHERE activation_id IS NOT NULL;

CREATE TABLE season_revision_notes (
  id                uuid PRIMARY KEY,
  schema_version    text NOT NULL DEFAULT '1.0',
  approval_event_id uuid NOT NULL REFERENCES approval_events(id),
  season_id         uuid NOT NULL REFERENCES seasons(id),
  gate_type         text NOT NULL CHECK (gate_type IN
    ('SEASON_CONCEPT','STORY_LOCK','CAST_LOCK','TEASER_FINAL','LAUNCH')),
  note_key          text NOT NULL CHECK (note_key <> ''),
  body              text NOT NULL CHECK (body <> ''),
  targets           jsonb NOT NULL DEFAULT '[]',   -- [{kind,id}] typed refs; kinds validated in Python
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (approval_event_id, note_key)
);
CREATE TRIGGER season_revision_notes_append_only BEFORE UPDATE OR DELETE ON season_revision_notes
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- Deferred (spec §2.3): a V3 season-gate REVISE carries >=1 matching note in the same
-- committed transaction (notes are inserted after the approval row). Installed HERE,
-- in 0030, after its referenced table exists (N1-1).
CREATE FUNCTION md_v3_revise_notes() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.action = 'REVISE' AND NEW.entity_type = 'season'
     AND md_season_version_of('season', NEW.entity_id) = 'v3'
     AND NOT EXISTS (SELECT 1 FROM season_revision_notes n
                      WHERE n.approval_event_id = NEW.id
                        AND n.season_id = NEW.entity_id AND n.gate_type = NEW.gate_type) THEN
    RAISE EXCEPTION 'v3 season revise requires revision notes' USING ERRCODE='check_violation';
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER approval_events_v3_notes AFTER INSERT ON approval_events
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION md_v3_revise_notes();

-- Schema-catalog guarantees for every 0030 table: refuse row DELETE (the mutable
-- tracks keep UPDATE; the append-only tables above already refuse UPDATE+DELETE),
-- refuse TRUNCATE, and refuse non-integer numbers (money integer micro-USD, time
-- integer ms) -- the 0026-style DO loop.
CREATE TRIGGER season_tracks_no_delete BEFORE DELETE ON season_tracks
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER episode_tracks_no_delete BEFORE DELETE ON episode_tracks
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER season_extensions_no_delete BEFORE DELETE ON season_extensions
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['season_tracks','episode_tracks','season_extensions',
                                   'gate_activations','gate_activation_events','season_revision_notes'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

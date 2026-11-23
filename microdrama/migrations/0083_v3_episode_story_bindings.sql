-- 0083 (B1 §2.6, B-4): v3_episode_story_bindings (phase-B §5.4, PB-10).
--
-- The STORY LOCK approval's episode↔pack link. The two revision columns are distinct
-- fences: content_revision is the episode track's fence value at approval;
-- story_lock_scope_revision records the originating STORY LOCK scope revision. Later
-- amendments (A4) append rows at the new content_revision; the current binding is the
-- row at the episode's current content_revision. Approval never reseals or modifies
-- the approved pack — the link lives only here. Append-only: B5's STORY LOCK decision
-- transaction is the sole writer.

CREATE TABLE v3_episode_story_bindings (
  episode_id                        uuid NOT NULL REFERENCES episodes(id),
  season_id                         uuid NOT NULL REFERENCES seasons(id),
  episode_number                    integer NOT NULL CHECK (episode_number >= 1),
  pack_record_id                    uuid NOT NULL,
  pack_version                      integer NOT NULL CHECK (pack_version >= 1),
  pack_sha256                       text NOT NULL CHECK (pack_sha256 ~ '^[0-9a-f]{64}$'),
  story_lock_approval_event_id      uuid NOT NULL REFERENCES approval_events(id),
  content_revision                  integer NOT NULL CHECK (content_revision >= 0),
  story_lock_scope_revision         integer NOT NULL CHECK (story_lock_scope_revision >= 0),
  created_at                        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (episode_id, content_revision)
);
CREATE TRIGGER v3_episode_story_bindings_append_only BEFORE UPDATE OR DELETE
  ON v3_episode_story_bindings FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['v3_episode_story_bindings'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

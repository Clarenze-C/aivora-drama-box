-- 0080 (B1 §2.2, B-1): the V3 story document store — append-only, slug-keyed.
--
-- Mirrors v2_contract_documents (M/0019) with the B1 differences pinned in the note:
-- slugs instead of class names (the one vocabulary serves the CHECK, the uuid5
-- derivation and the store registry), content_sha256 (the V3 field name) instead of
-- payload_sha256, planning_scope_id explicit (scope-keyed reads never parse the
-- record_id), and no rights_* columns (B owns no rights-bearing assets).
--
-- The schema-version CHECK requires an explicitly present JSON string: `payload ?
-- 'schema_version'` fails a missing key, jsonb_typeof(...) = 'string' fails a JSON
-- null and any non-string value, and the equality pins '3.0' (B1-1: the v0.1 form
-- passed SQL NULL through when the key was absent).
--
-- Immutability is enforced by the DDL, not store discipline (B1-1): only `current`
-- may change on an existing row (the supersede flag flip); the trigger freezes every
-- other column — identity, content, scope, timestamps and the validity window.

CREATE TABLE v3_story_documents (
  contract_type       text NOT NULL CHECK (contract_type IN (
                        'intake','proposals','bible','character','episode','continuity',
                        'critic','demands','seam','story-lock')),
  record_id           uuid NOT NULL,
  version             integer NOT NULL CHECK (version >= 1),
  payload             jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'
                                           AND payload ? 'schema_version'
                                           AND jsonb_typeof(payload->'schema_version') = 'string'
                                           AND payload->>'schema_version' = '3.0'),
  content_sha256      text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
  planning_scope_id   uuid NOT NULL,   -- the season id or the extension id; no FK:
                                       -- extensions are created later (A1 0030), and the
                                       -- scope-resolution rule (season or extension, same
                                       -- ownership) is enforced in Python at write time
                                       -- under the scope lock (B1 §8, OQ-7)
  valid_from          timestamptz NOT NULL,
  valid_until         timestamptz,
  current             boolean NOT NULL DEFAULT true,
  created_at          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (contract_type, record_id, version),
  CHECK (valid_until IS NULL OR valid_until > valid_from)
);
CREATE UNIQUE INDEX v3_story_documents_one_current
  ON v3_story_documents (contract_type, record_id) WHERE current;
CREATE TRIGGER v3_story_documents_identity_immutable BEFORE UPDATE ON v3_story_documents
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
      'contract_type','record_id','version','payload','content_sha256',
      'planning_scope_id','valid_from','valid_until','created_at');
CREATE TRIGGER v3_story_documents_no_delete BEFORE DELETE ON v3_story_documents
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- Statement TRUNCATE refusal + the integer-numbers guard: the 0031-style DO loop.
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['v3_story_documents'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

-- 0082 (B1 §2.5, B-3): the B1 LLM prompt registry (PB-6).
--
-- Asset-independent, own storage. The V2 render PromptManifest (whose validator
-- requires shot bindings with eligible asset references) and the V2 storage stay
-- unchanged (O-B6). No prompt texts ship in B1: owner_package admits only the
-- packages that own texts (B2-B5). text_sha256 is always the CALCULATED SHA-256 of
-- the canonical text (UTF-8, NFC, \n line endings) — no row ever carries a
-- hand-written hash (B1-12). Append-only: a prompt never silently changes meaning;
-- a change is version + 1 (the byte-compare refusal lives in the registry module).

CREATE TABLE v3_llm_prompts (
  prompt_id      text NOT NULL CHECK (prompt_id ~ '^[a-z0-9][a-z0-9_.\-]{0,119}$'),
  version        integer NOT NULL CHECK (version >= 1),
  canonical_text text NOT NULL CHECK (canonical_text <> ''),
  text_sha256    text NOT NULL CHECK (text_sha256 ~ '^[0-9a-f]{64}$'),
  owner_package  text NOT NULL CHECK (owner_package IN ('B2','B3','B4','B5')),
  created_at     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (prompt_id, version)
);
CREATE TRIGGER v3_llm_prompts_append_only BEFORE UPDATE OR DELETE ON v3_llm_prompts
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['v3_llm_prompts'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

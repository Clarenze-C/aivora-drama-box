-- 0081 (B1 §2.4, B-2): the generation-round identity store (PB-2).
--
-- A counter table, not an append-only document: it is coordination state, not story
-- content. Rows are created lazily (INSERT ... ON CONFLICT DO NOTHING, first value 1)
-- inside the transaction that first needs the identity; the advance is
-- UPDATE ... SET generation_round = generation_round + 1 RETURNING under the caller's
-- held scope-track lock (race-free). The guards make the table undeletable, its number
-- integral and its scope identity immutable (the mutable columns are the counter and
-- updated_at only).

CREATE TABLE v3_generation_rounds (
  planning_scope_id uuid PRIMARY KEY,
  generation_round  integer NOT NULL CHECK (generation_round >= 1),
  updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER v3_generation_rounds_scope_immutable BEFORE UPDATE ON v3_generation_rounds
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('planning_scope_id');
CREATE TRIGGER v3_generation_rounds_no_delete BEFORE DELETE ON v3_generation_rounds
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['v3_generation_rounds'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

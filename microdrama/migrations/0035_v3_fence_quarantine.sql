-- 0035 (A3 §1, §2): the jobs fence-input CHECK and the stale_artifacts evidence table.
--
-- One migration, one purpose (A3 §1): the SQL backstop for the V3 content fence and
-- the append-only quarantine evidence for stale/cancelled operation results. No other
-- change rides here: phase A adds no queue lanes, cancel reasons stay in jobs.outcome,
-- and worker-name ownership (§5.1) is a session advisory lock — no DDL.

-- §2.1: every V3 job (track IS NOT NULL) carries a well-formed expected_content_revision
-- in its input payload, exactly where A1's track_waits view reads it. The v1.0 regex
-- form is not reused: it accepted digit strings, JSON nulls and unbounded integers.
-- Every malformed shape evaluates to FALSE explicitly — never to SQL NULL (a NULL CHECK
-- result passes). jsonb normalises exponent forms (1e2 -> 100), so an integer-valued
-- number in any JSON spelling is admitted; fractional-valued ones never are.
ALTER TABLE jobs
  ADD CONSTRAINT jobs_v3_fence_input CHECK (
    track IS NULL                                            -- V1 branch, unconditional
    OR (
      input IS NOT NULL
      AND input ? 'expected_content_revision'                -- missing key   -> FALSE
      AND jsonb_typeof(input -> 'expected_content_revision') = 'number'
                                                             -- JSON null / string / boolean -> FALSE
      AND (input ->> 'expected_content_revision') ~ '^[0-9]+$'
                                                             -- fractional / negative forms -> FALSE
      AND (input ->> 'expected_content_revision')::numeric <= 2147483647
                                                             -- overflow past int4 -> FALSE
    )
  );

-- §2.2: append-only evidence, never current content (spec §7.1). reason distinguishes
-- the two cases the table carries: the revision race (actual > expected) and the
-- cancellation path (§4.1), whose expected and actual revisions may be EQUAL — the
-- N3-4 CHECK extension admits exactly that equality, and only for that reason.
CREATE TABLE stale_artifacts (
  id                        uuid PRIMARY KEY,
  schema_version            text NOT NULL DEFAULT '1.0',
  job_id                    uuid NOT NULL REFERENCES jobs(id),
  operation_id              uuid REFERENCES provider_operations(id),
  season_id                 uuid NOT NULL REFERENCES seasons(id),
  episode_id                uuid REFERENCES episodes(id),
  extension_id              uuid REFERENCES season_extensions(id),
  track                     text NOT NULL CHECK (track IN ('planning','production','release')),
  artifact_refs             jsonb NOT NULL DEFAULT '[]',  -- [{kind,id,object_key,sha256}] evidence
  receipt_refs              jsonb NOT NULL DEFAULT '[]',  -- [{kind,id}] reservation/charge refs
  expected_content_revision integer NOT NULL CHECK (expected_content_revision >= 0),
  actual_content_revision   integer NOT NULL CHECK (actual_content_revision >= 0),
  -- N3-4: the v1.0 CHECK (actual > expected) could not represent a cancelled result
  -- whose expected and actual revisions are EQUAL -- a result that must not be
  -- installed because its scope was cancelled, at unchanged revision. Equality rows
  -- exist only for that cancellation path; strict inequality remains the stale-work
  -- evidence.
  CHECK (actual_content_revision >= expected_content_revision),
  CHECK (actual_content_revision > expected_content_revision
         OR reason = 'cancelled_operation_result'),
  reason                    text NOT NULL CHECK (reason IN ('stale_content_revision',
                                   'cancelled_operation_result')),
  created_at                timestamptz NOT NULL DEFAULT now()
);
-- One evidence row per (job, operation): a replayed collector must not duplicate it.
CREATE UNIQUE INDEX stale_artifacts_one_per_job_operation ON stale_artifacts
  (job_id, COALESCE(operation_id, '00000000-0000-0000-0000-000000000000'::uuid));
CREATE TRIGGER stale_artifacts_append_only BEFORE UPDATE OR DELETE ON stale_artifacts
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- 0026-style DO loop: statement TRUNCATE refusal + the integer-numbers guard; the
-- catalog tests then cover the table automatically.
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['stale_artifacts'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

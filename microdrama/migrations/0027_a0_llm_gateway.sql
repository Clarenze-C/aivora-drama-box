-- 0027 A0 (spec v0.4 §5.5/§5.6): the LLM subscription plumbing.
--
-- 1) llm.subscription joins the unmetered kinds: migration 0016's per-kind linkage CHECK
--    is relaxed for exactly that kind (job linkage stays mandatory; the application guard
--    core.provider_ops.begin still refuses every other kind without a reservation).
-- 2) provider_operations gains the terminal REFUSED_PRELAUNCH admission-refusal state
--    (reachable from PENDING_SUBMIT/SUBMITTED/RUNNING only for llm.subscription with
--    launched=false evidence, enforced in record_result; PENDING_SUBMIT -> CANCELLED is
--    likewise kind- and evidence-gated at the application layer).
-- 3) jobs carries the persisted deferral record (A0 §5.2): defer_reason under a CHECK
--    for the closed DeferReason vocabulary at the jobs write boundary (A1 ruling OQ-3),
--    and consumed_attempt recording whether the current claim incremented attempt (a
--    WAITING_EXTERNAL polling claim does not), so defer() refunds exactly an increment.
-- 4) The three LLM record tables (§5.6) with the house guards: no delete, no truncate,
--    integer-only JSONB everywhere (arbitrary JSON lives in TEXT columns hash-bound).
--    Attempts and quota observations are append-only.

ALTER TABLE provider_operations DROP CONSTRAINT provider_operations_state_check;
ALTER TABLE provider_operations
  ADD CONSTRAINT provider_operations_state_check CHECK (
    state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING','SUCCEEDED','FAILED','CANCELLED',
              'UNKNOWN','NOT_FOUND','REFUSED_PRELAUNCH')
  );

ALTER TABLE provider_operations DROP CONSTRAINT provider_operations_linked;
ALTER TABLE provider_operations
  ADD CONSTRAINT provider_operations_linked CHECK (
    job_id IS NOT NULL
    AND (
      reservation_id IS NOT NULL
      OR operation_kind IN ('publish.submit_slot', 'publish.poll_status',
                            'publish.reconcile_slot', 'publish.update_metadata',
                            'llm.subscription')
    )
  );

ALTER TABLE jobs ADD COLUMN defer_reason text
  CHECK (defer_reason IN ('QUOTA_5H','PACE_WEEK','QUOTA_UNREADABLE','CONCURRENCY',
                          'BUDGET','GATEWAY_UNAVAILABLE','PROVIDER_RATE_LIMITED','RATE_LIMITED'));
ALTER TABLE jobs ADD COLUMN consumed_attempt boolean NOT NULL DEFAULT false;

-- One row per logical call (transport recovery reuses the invocation; a new content
-- attempt gets a new logical_call_id and therefore a new row).
CREATE TABLE llm_invocations (
  id                       uuid PRIMARY KEY,
  schema_version           text NOT NULL DEFAULT '1.0',
  logical_call_id          text NOT NULL UNIQUE,
  invocation_id            uuid NOT NULL UNIQUE,
  operation_id             uuid REFERENCES provider_operations(id),
  job_id                   uuid NOT NULL REFERENCES jobs(id),
  season_id                uuid,
  episode_id               uuid,
  profile                  text NOT NULL,
  model                    text NOT NULL,
  max_budget_microusd      bigint NOT NULL CHECK (max_budget_microusd BETWEEN 1 AND 3000000),
  frozen_call_text         text NOT NULL,
  frozen_call_sha256       text NOT NULL CHECK (frozen_call_sha256 ~ '^[0-9a-f]{64}$'),
  structured_output_text   text,
  structured_output_sha256 text CHECK (structured_output_sha256 ~ '^[0-9a-f]{64}$'),
  CONSTRAINT llm_invocations_structured_output_paired
    CHECK ((structured_output_text IS NULL) = (structured_output_sha256 IS NULL)),
  model_usage              jsonb NOT NULL DEFAULT '{}'::jsonb,
  cost_estimate_microusd   bigint,
  usage_unavailable        boolean NOT NULL DEFAULT false,
  outcome                  text,
  policy_identity          text,
  cli_version              text,
  cancel_requested_at_ms   bigint CHECK (cancel_requested_at_ms IS NULL OR cancel_requested_at_ms >= 0),
  started_at_ms            bigint CHECK (started_at_ms IS NULL OR started_at_ms >= 0),
  ended_at_ms              bigint CHECK (ended_at_ms IS NULL OR ended_at_ms >= 0),
  -- consecutive connect-level transport failures (A0 §5.1): each GATEWAY_UNAVAILABLE
  -- deferral increments it; a durable SUBMITTED resets it; 10 consecutive block the step.
  transport_failures       integer NOT NULL DEFAULT 0 CHECK (transport_failures >= 0),
  created_at               timestamptz NOT NULL DEFAULT now(),
  updated_at               timestamptz NOT NULL DEFAULT now(),
  revision                 integer NOT NULL DEFAULT 0 CHECK (revision >= 0)
);
CREATE INDEX llm_invocations_job_idx ON llm_invocations (job_id);
CREATE TRIGGER llm_invocations_identity_immutable BEFORE UPDATE ON llm_invocations
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'logical_call_id', 'invocation_id', 'operation_id', 'job_id', 'season_id', 'episode_id',
    'profile', 'model', 'max_budget_microusd', 'frozen_call_text', 'frozen_call_sha256');
    -- structured_output_text/sha256 are deliberately NOT immutable: they are
    -- written once, at settlement, together with the outcome metering columns.

-- Every prior admission attempt's result, kept forever (append-only: the row is written
-- once, complete, when the attempt settles).
CREATE TABLE llm_invocation_attempts (
  invocation_id  uuid NOT NULL REFERENCES llm_invocations(invocation_id),
  attempt        integer NOT NULL CHECK (attempt >= 1),
  outcome        text NOT NULL,
  launched       boolean NOT NULL,
  refusal_reason text,
  retry_at_ms    bigint CHECK (retry_at_ms IS NULL OR retry_at_ms >= 0),
  result_sha256  text CHECK (result_sha256 ~ '^[0-9a-f]{64}$'),
  ended_at_ms    bigint CHECK (ended_at_ms IS NULL OR ended_at_ms >= 0),
  PRIMARY KEY (invocation_id, attempt)
);
CREATE TRIGGER llm_invocation_attempts_append_only BEFORE UPDATE OR DELETE
  ON llm_invocation_attempts FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- One quota observation per attempt: integer basis points and integer ms (fractional
-- utilisation is normalised upstream; the integer guard holds). uncertainty is the set of
-- attribution doubts; it is empty only when exclusivity is established (all four bp
-- readings present), and every unreadable observation carries at least one doubt.
CREATE TABLE quota_observations (
  invocation_id        uuid NOT NULL REFERENCES llm_invocations(invocation_id),
  attempt              integer NOT NULL CHECK (attempt >= 1),
  five_hour_before_bp  integer CHECK (five_hour_before_bp IS NULL OR five_hour_before_bp BETWEEN 0 AND 10000),
  five_hour_after_bp   integer CHECK (five_hour_after_bp IS NULL OR five_hour_after_bp BETWEEN 0 AND 10000),
  five_hour_reset_at_ms bigint CHECK (five_hour_reset_at_ms IS NULL OR five_hour_reset_at_ms >= 0),
  week_before_bp       integer CHECK (week_before_bp IS NULL OR week_before_bp BETWEEN 0 AND 10000),
  week_after_bp        integer CHECK (week_after_bp IS NULL OR week_after_bp BETWEEN 0 AND 10000),
  week_reset_at_ms     bigint CHECK (week_reset_at_ms IS NULL OR week_reset_at_ms >= 0),
  unreadable           boolean NOT NULL DEFAULT false,
  concurrent_jobs_ms   bigint NOT NULL DEFAULT 0 CHECK (concurrent_jobs_ms >= 0),
  uncertainty          jsonb NOT NULL DEFAULT '[]'::jsonb,
  PRIMARY KEY (invocation_id, attempt),
  CONSTRAINT quota_observations_uncertainty_requires_readings CHECK (
    jsonb_array_length(uncertainty) > 0
    OR (
      five_hour_before_bp IS NOT NULL AND five_hour_after_bp IS NOT NULL
      AND week_before_bp IS NOT NULL AND week_after_bp IS NOT NULL
    )
  ),
  CONSTRAINT quota_observations_unreadable_needs_uncertainty
    CHECK (NOT unreadable OR jsonb_array_length(uncertainty) > 0)
);
CREATE TRIGGER quota_observations_append_only BEFORE UPDATE OR DELETE
  ON quota_observations FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

-- House guards on the new tables (0009's loops only covered tables existing then).
DO $$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['llm_invocations','llm_invocation_attempts','quota_observations'] LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE DELETE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation()',
                   t || '_no_delete', t);
    EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',
                   t || '_no_truncate', t);
    EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',
                   t || '_integer_numbers', t);
  END LOOP;
END $$;

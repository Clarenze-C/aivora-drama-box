-- 0050 (A6b §1-§2): the durable scheduler period identity (spec §9.1.2).
--
-- Three append-only tables behind the singleton tick (§3):
--  * scheduler_ticks — one row per executed tick (a lock-skip writes nothing; health
--    reads the last SUCCEEDED one);
--  * scheduler_firings — the durable (trigger, period_key) identity: a claimed period
--    is never rewritten and never re-fired. period_key stores the RAW period token
--    (a bucket integer for interval triggers, the scheduled local date YYYY-MM-DD for
--    calendar triggers); the sched:{id}: prefix lives in job semantic keys only (N6-3).
--    effect_mode 'CUTOVER' exists only for the one-time schedule_state cutover's
--    provenance rows (§5) — a period claimed by the cutover, never by an executed effect;
--  * scheduler_effect_intents — durable intents for multi-transaction direct actions
--    (§4): state PENDING -> COMPLETED | FAILED | SUPERSEDED is the only mutable part.
--
-- Guards per the M/0017 pattern: md_immutable_columns on identity columns,
-- md_forbid_mutation on DELETE/TRUNCATE, md_forbid_non_integer_numbers on
-- INSERT OR UPDATE. `effect` is an open-shape CHECK, not a closed enum: phase B+
-- schedules add effects without a migration per phase (§2).

-- One row per executed tick (ownership skips write nothing; §3). Health reads this (§6).
CREATE TABLE scheduler_ticks (
  id             uuid PRIMARY KEY,
  schema_version text NOT NULL DEFAULT '1.0',
  started_at     timestamptz NOT NULL,
  finished_at    timestamptz,
  host           text NOT NULL CHECK (host ~ '^[a-z0-9][a-z0-9._\-]{0,80}$'),
  pid            integer NOT NULL CHECK (pid > 0),
  status         text NOT NULL CHECK (status IN ('RUNNING','SUCCEEDED','FAILED','ABORTED_LOST_OWNERSHIP')),
  fired          jsonb NOT NULL DEFAULT '[]'::jsonb,   -- trigger ids fired this tick
  errors         jsonb NOT NULL DEFAULT '[]'::jsonb,   -- per-trigger AND per-sweep-item errors
  report         jsonb                                   -- FireReport.as_dict() (S/scheduling/service.py)
);
CREATE TRIGGER scheduler_ticks_identity_immutable BEFORE UPDATE ON scheduler_ticks
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('id','started_at','host','pid');
CREATE TRIGGER scheduler_ticks_no_delete BEFORE DELETE ON scheduler_ticks
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_ticks_no_truncate BEFORE TRUNCATE ON scheduler_ticks
  FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_ticks_integer_numbers BEFORE INSERT OR UPDATE ON scheduler_ticks
  FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers();

-- The durable period identity (spec §9.1.2). Append-only: a claimed period is never rewritten.
-- period_key stores the RAW period token (§5): a bucket integer for interval triggers, the
-- scheduled local date YYYY-MM-DD for calendar triggers. The sched:{id}: prefix stays in job
-- semantic keys only (N6-3).
CREATE TABLE scheduler_firings (
  id             uuid PRIMARY KEY,
  schema_version text NOT NULL DEFAULT '1.0',
  trigger_id     text NOT NULL CHECK (trigger_id ~ '^[a-z0-9][a-z0-9._\-]{1,80}$'),
  trigger_kind   text NOT NULL CHECK (trigger_kind IN ('interval','calendar')),
  period_key     text NOT NULL CHECK (period_key ~ '^([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]+)$'),
  period_start   timestamptz NOT NULL,                  -- bucket start / local midnight (§5)
  fired_at       timestamptz NOT NULL,
  tick_id        uuid NOT NULL REFERENCES scheduler_ticks(id),
  effect_mode    text NOT NULL CHECK (effect_mode IN ('ATOMIC','INTENTS','CUTOVER')),
  UNIQUE (trigger_id, period_key)
);
CREATE TRIGGER scheduler_firings_identity_immutable BEFORE UPDATE ON scheduler_firings
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'id','trigger_id','trigger_kind','period_key','period_start','fired_at','tick_id','effect_mode');
CREATE TRIGGER scheduler_firings_no_delete BEFORE DELETE ON scheduler_firings
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_firings_no_truncate BEFORE TRUNCATE ON scheduler_firings
  FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_firings_integer_numbers BEFORE INSERT OR UPDATE ON scheduler_firings
  FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers();

-- Durable effect intents for multi-transaction direct actions (§4). State is the only
-- mutable part: PENDING -> COMPLETED | FAILED | SUPERSEDED. Never deleted.
CREATE TABLE scheduler_effect_intents (
  id             uuid PRIMARY KEY,
  schema_version text NOT NULL DEFAULT '1.0',
  trigger_id     text NOT NULL CHECK (trigger_id ~ '^[a-z0-9][a-z0-9._\-]{1,80}$'),
  period_key     text NOT NULL,
  effect         text NOT NULL CHECK (effect ~ '^[a-z][a-z0-9_]{2,60}$'),  -- open pattern: new
                                                                -- effects arrive per phase (§4)
  state          text NOT NULL CHECK (state IN ('PENDING','COMPLETED','SUPERSEDED','FAILED')),
  failure_kind   text CHECK (failure_kind IN ('RETRYABLE','TERMINAL')),   -- set when FAILED (§4)
  started_at     timestamptz NOT NULL,
  finished_at    timestamptz,
  tick_id        uuid NOT NULL REFERENCES scheduler_ticks(id),
  summary        jsonb,
  UNIQUE (trigger_id, period_key, effect)
);
CREATE TRIGGER scheduler_effect_intents_identity_immutable BEFORE UPDATE ON scheduler_effect_intents
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'id','trigger_id','period_key','effect','started_at','tick_id');
CREATE TRIGGER scheduler_effect_intents_no_delete BEFORE DELETE ON scheduler_effect_intents
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_effect_intents_no_truncate BEFORE TRUNCATE ON scheduler_effect_intents
  FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER scheduler_effect_intents_integer_numbers BEFORE INSERT OR UPDATE ON scheduler_effect_intents
  FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers();
CREATE INDEX scheduler_effect_intents_pending ON scheduler_effect_intents (trigger_id, effect)
  WHERE state = 'PENDING';

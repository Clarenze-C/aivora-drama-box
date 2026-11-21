-- 0040 (A6a §4): the Dramabox Bot delivery chain's two tables (spec §8.2–8.3).
--
-- `notification_intents` is one row per (event, channel), written only by the bot
-- handler inside the dispatch transaction (unique per event+channel; no backfill —
-- an event dispatched before the handler was registered never gains one).
-- `notification_attempts` is the per-attempt protocol: a uniquely numbered CLAIMED
-- row committed BEFORE the send, its outcome persisted after — an outcome row is
-- final, and an unfinished CLAIMED found at recovery is AMBIGUOUS (spec §8.3).
--
-- Guarded per A1 §2 (0036 style): identity columns immutable; both tables refuse
-- TRUNCATE and non-integer numbers; a terminal intent is never rewritten; at most
-- one possible_duplicate attempt per intent (the global ambiguous-retry cap) and
-- the flag is provable from history (an earlier AMBIGUOUS attempt).

CREATE TABLE notification_intents (
  id                     uuid PRIMARY KEY,
  schema_version         text NOT NULL DEFAULT '1.0',
  event_id               uuid NOT NULL REFERENCES domain_events(event_id),
  channel                text NOT NULL CHECK (channel IN ('telegram')),
  state                  text NOT NULL CHECK (state IN ('PENDING','SENDING','DELIVERED','DEAD_LETTER')),
  attempts_used          integer NOT NULL DEFAULT 0 CHECK (attempts_used >= 0),
  ambiguous_retries_used integer NOT NULL DEFAULT 0 CHECK (ambiguous_retries_used IN (0, 1)),
  next_attempt_at        timestamptz,
                           -- persisted backoff/retry timestamp; NULL = due immediately
  last_error_kind        text,
  dead_letter_reason     text,
  delivered_message_id   bigint,
  delivered_at           timestamptz,
  dead_lettered_at       timestamptz,
  created_at             timestamptz NOT NULL DEFAULT now(),
  updated_at             timestamptz NOT NULL DEFAULT now(),
  CHECK ((state = 'DELIVERED') = (delivered_at IS NOT NULL)),
  CHECK ((state = 'DEAD_LETTER') = (dead_lettered_at IS NOT NULL)),
  UNIQUE (event_id, channel)
);
CREATE INDEX notification_intents_due_idx
  ON notification_intents (channel, state, next_attempt_at);
CREATE TRIGGER notification_intents_identity_immutable BEFORE UPDATE ON notification_intents
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('schema_version','event_id','channel',
                                                     'created_at');

-- The intent stops visibly: a terminal row (DELIVERED / DEAD_LETTER) is never
-- updated again, by any writer including direct SQL.
CREATE FUNCTION md_notification_intent_terminal() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.state IN ('DELIVERED','DEAD_LETTER') THEN
    RAISE EXCEPTION 'a terminal notification intent is never rewritten (state %)', OLD.state
      USING ERRCODE = 'check_violation',
            CONSTRAINT = 'notification_intents_terminal_immutable';
  END IF;
  NEW.updated_at := clock_timestamp();
  RETURN NEW;
END $$;
CREATE TRIGGER notification_intent_terminal BEFORE UPDATE ON notification_intents
  FOR EACH ROW EXECUTE FUNCTION md_notification_intent_terminal();

CREATE TABLE notification_attempts (
  id                   uuid PRIMARY KEY,
  schema_version       text NOT NULL DEFAULT '1.0',
  intent_id            uuid NOT NULL REFERENCES notification_intents(id),
  attempt_no           integer NOT NULL CHECK (attempt_no >= 1),
  state                text NOT NULL CHECK (state IN ('CLAIMED','DELIVERED','NOT_SENT',
                                                       'FAILED_PERMANENT','AMBIGUOUS')),
  possible_duplicate   boolean NOT NULL DEFAULT FALSE,
  provider_message_id  bigint,
  error_kind           text,
  error_detail         text,
  retry_after_seconds  integer,
  claimed_at           timestamptz NOT NULL DEFAULT now(),
  sent_at              timestamptz,
  outcome_at           timestamptz,
  CHECK ((state = 'CLAIMED') = (outcome_at IS NULL)),
  CHECK (state <> 'CLAIMED' OR sent_at IS NULL),
  CHECK (state <> 'DELIVERED' OR provider_message_id IS NOT NULL),
  CHECK (state <> 'NOT_SENT' OR retry_after_seconds IS NOT NULL),
  UNIQUE (intent_id, attempt_no)
);
CREATE TRIGGER notification_attempts_identity_immutable BEFORE UPDATE ON notification_attempts
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('schema_version','intent_id','attempt_no',
                                                     'possible_duplicate','claimed_at');

-- An outcome is final: the only legal UPDATE is CLAIMED -> one outcome write.
CREATE FUNCTION md_notification_attempt_outcome_final() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF OLD.outcome_at IS NOT NULL THEN
      RAISE EXCEPTION 'a notification attempt outcome is final (attempt % of intent %)',
        OLD.attempt_no, OLD.intent_id
        USING ERRCODE = 'check_violation',
              CONSTRAINT = 'notification_attempts_outcome_final';
    END IF;
    IF OLD.state <> 'CLAIMED' THEN
      RAISE EXCEPTION 'a resolved attempt is never rewritten'
        USING ERRCODE = 'check_violation',
              CONSTRAINT = 'notification_attempts_outcome_final';
    END IF;
    IF NEW.state = 'CLAIMED' THEN
      RAISE EXCEPTION 'a resolved attempt never returns to CLAIMED'
        USING ERRCODE = 'check_violation',
              CONSTRAINT = 'notification_attempts_outcome_final';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER notification_attempt_outcome_final BEFORE INSERT OR UPDATE
  ON notification_attempts
  FOR EACH ROW EXECUTE FUNCTION md_notification_attempt_outcome_final();

-- The ambiguous retry is counted globally per intent: at most one flagged attempt
-- ever, and the flag is provable from history (an earlier AMBIGUOUS attempt of the
-- same intent).
CREATE UNIQUE INDEX notification_attempts_one_duplicate
  ON notification_attempts (intent_id) WHERE possible_duplicate;
CREATE FUNCTION md_notification_duplicate_provable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.possible_duplicate AND NOT EXISTS (
    SELECT 1 FROM notification_attempts a
     WHERE a.intent_id = NEW.intent_id AND a.state = 'AMBIGUOUS' AND a.id <> NEW.id) THEN
    RAISE EXCEPTION 'possible_duplicate requires an earlier ambiguous attempt of the same intent'
      USING ERRCODE = 'check_violation',
            CONSTRAINT = 'notification_attempts_duplicate_provable';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER notification_duplicate_provable BEFORE INSERT OR UPDATE ON notification_attempts
  FOR EACH ROW EXECUTE FUNCTION md_notification_duplicate_provable();

-- 0026/0027-style DO loop: row DELETE refusal + statement TRUNCATE refusal + the
-- integer-numbers guard; the catalog tests then cover both tables automatically.
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['notification_intents','notification_attempts'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE DELETE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_delete',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

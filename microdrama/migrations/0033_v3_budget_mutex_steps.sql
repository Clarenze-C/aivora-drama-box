-- 0033 (A2 §2.2): the season budget mutex, budget_steps and step attribution.
--
-- season_budget_mutex: one row per V3 season, created with the season (§4); every
-- commitment-changing path takes it FOR UPDATE before any rank-7b lock (LOCK-ORDER
-- rank 7a). budget_steps: the per-season step budgets (setup steps step_01..step_04,
-- step_10, launch; production steps step_05..step_09 keep their real identities; the
-- derived episode_production envelope), counters mirrored by the ledger. Every V3
-- reservation and charge carries its step_key (V1 rows stay NULL); reservation step
-- identity is immutable; charges carry their reservation's step, and an unreserved
-- V3 receipt names a budgeted step of its account kind.

CREATE TABLE season_budget_mutex (
  season_id  uuid PRIMARY KEY REFERENCES seasons(id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE FUNCTION md_v3_season_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT workflow_version FROM seasons WHERE id = NEW.season_id) <> 'v3' THEN
    RAISE EXCEPTION 'v3 budget records exist only for v3 seasons'
      USING ERRCODE='check_violation'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER season_budget_mutex_v3_only BEFORE INSERT ON season_budget_mutex
  FOR EACH ROW EXECUTE FUNCTION md_v3_season_only();
CREATE TRIGGER season_budget_mutex_append_only BEFORE UPDATE OR DELETE ON season_budget_mutex
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();

CREATE TABLE budget_steps (
  season_id                       uuid NOT NULL REFERENCES seasons(id),
  step_key                        text NOT NULL CHECK (step_key IN
                                    ('step_01','step_02','step_03','step_04','step_05','step_06',
                                     'step_07','step_08','step_09','step_10','launch',
                                     'episode_production')),
  cap_micro_usd                   bigint NOT NULL CHECK (cap_micro_usd >= 0),
  reserved_outstanding_micro_usd  bigint NOT NULL DEFAULT 0 CHECK (reserved_outstanding_micro_usd >= 0),
  accrued_micro_usd               bigint NOT NULL DEFAULT 0 CHECK (accrued_micro_usd >= 0),
  settled_micro_usd               bigint NOT NULL DEFAULT 0 CHECK (settled_micro_usd >= 0),
  revision                        integer NOT NULL DEFAULT 0 CHECK (revision >= 0),
  created_at                      timestamptz NOT NULL DEFAULT now(),
  updated_at                      timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (season_id, step_key)
);
CREATE TRIGGER budget_steps_identity_immutable BEFORE UPDATE ON budget_steps
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('season_id', 'step_key', 'created_at');
-- counters stay updatable; rows are never deleted (the 0015 mutable-table pattern):
CREATE TRIGGER budget_steps_no_delete BEFORE DELETE ON budget_steps
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- no-TRUNCATE (statement form: TRUNCATE has no rows, a FOR EACH ROW form is invalid
-- DDL — N2R2-6) and integer-numbers guards for both new tables, via the §2 DO loop:
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['season_budget_mutex','budget_steps'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

ALTER TABLE reservations ADD COLUMN step_key text;
ALTER TABLE charges      ADD COLUMN step_key text;

-- Reservation step identity is immutable (N2-8): 0003's trigger is recreated with
-- its exact column list (0003:93) plus step_key.
DROP TRIGGER reservations_identity_immutable ON reservations;
CREATE TRIGGER reservations_identity_immutable BEFORE UPDATE ON reservations
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'account_id', 'request_id', 'semantic_key', 'request_hash',
    'category', 'reserved_micro_usd', 'price', 'ceilings', 'step_key');

CREATE FUNCTION md_reservation_step_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE a record; v text;
BEGIN
  SELECT scope_kind, season_id INTO a FROM budget_accounts WHERE id = NEW.account_id;
  v := (SELECT workflow_version FROM seasons WHERE id = a.season_id);
  IF v = 'v1' THEN
    IF NEW.step_key IS NOT NULL THEN
      RAISE EXCEPTION 'v1 reservations carry no step' USING ERRCODE='check_violation'; END IF;
  ELSE  -- v3: SEASON_SETUP and post-LOCK EPISODE accounts take reservations, under their real step
    IF NEW.step_key IS NULL OR a.scope_kind NOT IN ('EPISODE','SEASON_SETUP')
       OR NOT EXISTS (SELECT 1 FROM budget_steps s
                       WHERE s.season_id = a.season_id AND s.step_key = NEW.step_key)
       OR (a.scope_kind = 'EPISODE' AND NEW.step_key NOT IN
           ('step_05','step_06','step_07','step_08','step_09'))
       OR (a.scope_kind = 'SEASON_SETUP' AND NEW.step_key NOT IN
           ('step_01','step_02','step_03','step_04','step_10','launch')) THEN
      RAISE EXCEPTION 'v3 reservations must name a budgeted step of their account kind'
        USING ERRCODE='check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER reservations_step_rules BEFORE INSERT OR UPDATE ON reservations
  FOR EACH ROW EXECUTE FUNCTION md_reservation_step_rules();

CREATE FUNCTION md_charge_step_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE a record; r record;
BEGIN
  SELECT scope_kind, season_id INTO a FROM budget_accounts WHERE id = NEW.account_id;
  IF (SELECT workflow_version FROM seasons WHERE id = a.season_id) = 'v1' THEN
    IF NEW.step_key IS NOT NULL THEN
      RAISE EXCEPTION 'v1 charges carry no step' USING ERRCODE='check_violation'; END IF;
  ELSIF NEW.reservation_id IS NOT NULL THEN
    SELECT step_key INTO r FROM reservations WHERE id = NEW.reservation_id;
    IF NEW.step_key IS DISTINCT FROM r.step_key THEN
      RAISE EXCEPTION 'a charge carries its reservation''s step' USING ERRCODE='check_violation';
    END IF;
  ELSE  -- unreserved V3 receipt: the caller's step, validated like a reservation (N2-8)
    IF NOT EXISTS (SELECT 1 FROM budget_steps s
                    WHERE s.season_id = a.season_id AND s.step_key = NEW.step_key
                      AND ((a.scope_kind = 'EPISODE' AND s.step_key IN
                            ('step_05','step_06','step_07','step_08','step_09'))
                        OR (a.scope_kind = 'SEASON_SETUP' AND s.step_key IN
                            ('step_01','step_02','step_03','step_04','step_10','launch')))) THEN
      RAISE EXCEPTION 'unreserved v3 charges must name a budgeted step of their account kind'
        USING ERRCODE='check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER charges_step_rules BEFORE INSERT ON charges
  FOR EACH ROW EXECUTE FUNCTION md_charge_step_rules();

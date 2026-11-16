-- 0032 (A2 §2.1): account kinds and the budget-account hierarchy.
--
-- scope_kind grows SEASON_SETUP and SEASON (plain CHECK replacement); the flat cap
-- bound becomes a per-kind bound inside md_budget_account_rules (V1 kinds keep the
-- ≤ US$10 bound verbatim, the season kinds allow ≤ US$1,000 — the sanity ceiling;
-- the policy limit stays in Python); the 0003:27-28 committed-vs-cap CHECK moves
-- into the same trigger as the identical row-local predicate (0034 swaps its
-- middle term for md_row_effective_cap once amendments exist — N2-2); and
-- parent_account_id attaches a child account to its season's SEASON account at
-- STORY LOCK, set once (§2.1's set-once trigger). Season-scope accounts exist only
-- for v3 seasons; each season has at most one SEASON_SETUP and one SEASON account
-- (unique partial indexes). The V1 EPISODE/SEASON_RESEARCH indexes stay verbatim.

DO $$ BEGIN
  -- Fail loudly if the 0003 names drift: this migration replaces exactly these
  -- three constraints (scope-kind membership, the flat cap bound, the
  -- committed-vs-cap predicate).
  ALTER TABLE budget_accounts DROP CONSTRAINT budget_accounts_scope_kind_check;
  ALTER TABLE budget_accounts DROP CONSTRAINT budget_accounts_cap_micro_usd_check;
  ALTER TABLE budget_accounts DROP CONSTRAINT budget_accounts_check2;
END $$;

ALTER TABLE budget_accounts
  ADD CONSTRAINT budget_accounts_scope_kind_check
    CHECK (scope_kind IN ('EPISODE','SEASON_RESEARCH','SEASON_SETUP','SEASON'));

ALTER TABLE budget_accounts
  ADD COLUMN parent_account_id uuid REFERENCES budget_accounts(id);

CREATE UNIQUE INDEX budget_accounts_setup_idx ON budget_accounts (season_id)
  WHERE scope_kind = 'SEASON_SETUP';
CREATE UNIQUE INDEX budget_accounts_season_idx ON budget_accounts (season_id)
  WHERE scope_kind = 'SEASON';

CREATE FUNCTION md_budget_account_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v text; p record;
BEGIN
  v := (SELECT workflow_version FROM seasons WHERE id = NEW.season_id);
  IF NEW.scope_kind IN ('SEASON_SETUP','SEASON') AND v <> 'v3' THEN
    RAISE EXCEPTION 'season-scope budget accounts exist only for v3 seasons'
      USING ERRCODE='check_violation'; END IF;
  IF NEW.cap_micro_usd < 0 OR (NEW.scope_kind IN ('EPISODE','SEASON_RESEARCH')
      AND NEW.cap_micro_usd > 10000000) OR NEW.cap_micro_usd > 1000000000 THEN
    RAISE EXCEPTION 'cap out of range for scope kind' USING ERRCODE='check_violation'; END IF;
  -- 0032 form: the row's own base cap. 0034 CREATE OR REPLACEs this function,
  -- changing only this middle term to md_row_effective_cap(NEW.id,
  -- NEW.cap_micro_usd) (amendment-aware; N2-2). Inside a BEFORE INSERT trigger
  -- the account row does not exist yet, so the guard never selects the
  -- not-yet-inserted account: a fresh account cannot have amendments, and on
  -- UPDATE the base cap is immutable, so NEW.cap_micro_usd is exact in both.
  IF NEW.reserved_outstanding_micro_usd + NEW.accrued_micro_usd + NEW.settled_micro_usd
     > NEW.cap_micro_usd + NEW.overrun_micro_usd THEN
    RAISE EXCEPTION 'committed spend exceeds the effective cap unless recorded as overrun'
      USING ERRCODE='check_violation'; END IF;
  IF NEW.parent_account_id IS NOT NULL THEN
    SELECT scope_kind, season_id INTO p FROM budget_accounts WHERE id = NEW.parent_account_id;
    IF NEW.scope_kind NOT IN ('EPISODE','SEASON_SETUP') OR p.scope_kind <> 'SEASON'
       OR p.season_id <> NEW.season_id THEN
      RAISE EXCEPTION 'only a child account may reference its season''s SEASON account'
        USING ERRCODE='check_violation'; END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER budget_accounts_rules BEFORE INSERT OR UPDATE ON budget_accounts
  FOR EACH ROW EXECUTE FUNCTION md_budget_account_rules();

CREATE FUNCTION md_budget_parent_set_once() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'UPDATE' AND OLD.parent_account_id IS NOT NULL
     AND NEW.parent_account_id IS DISTINCT FROM OLD.parent_account_id THEN
    RAISE EXCEPTION 'budget account parent is set once at STORY LOCK'
      USING ERRCODE='check_violation'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER budget_accounts_parent_set_once BEFORE UPDATE ON budget_accounts
  FOR EACH ROW EXECUTE FUNCTION md_budget_parent_set_once();

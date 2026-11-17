-- 0034 (A2 §2.3/§5): cap amendments, the effective cap and the function-only write
-- boundary.
--
-- account_cap_amendments is append-only, human-session- and season-owner-guarded,
-- v3-only, xact-stamped, consistency-guarded (deferred, against the transaction's
-- final state), lineage-unique — and writable only through md_apply_cap_amendment
-- (SECURITY DEFINER, pinned search path, schema-qualified), which re-runs the
-- verified hierarchy protocol (mutex verified, attachment re-read under it —
-- N2R2-1), validates the prior tip under the locks (N2R2-2), captures the category
-- baseline under the category locks BEFORE any delta is applied (N2R3-1; '{}'
-- only on the SEASON aggregate — N2R4-1), applies the deltas once, inserts the
-- amendment and advances budget_accounts.amendment_revision atomically. The
-- runtime role md_runtime gets exactly the working-table SELECT/UPDATE and the
-- function EXECUTE — never table INSERT (N2R2-3/N2R3-2).

CREATE TABLE account_cap_amendments (
  id                      uuid PRIMARY KEY,
  account_id              uuid NOT NULL REFERENCES budget_accounts(id),
  predecessor_id          uuid REFERENCES account_cap_amendments(id),
  account_revision        integer NOT NULL CHECK (account_revision >= 1),
  old_effective_micro_usd bigint NOT NULL CHECK (old_effective_micro_usd >= 0),
  new_effective_micro_usd bigint NOT NULL CHECK (new_effective_micro_usd >= 0),
  category_deltas         jsonb NOT NULL,   -- {category: delta int}; must sum to new-old
  category_baseline       jsonb NOT NULL,   -- {category: allocated_micro_usd captured under
                                            -- the function's category locks BEFORE any delta is
                                            -- applied}; SQL-visible apply-once evidence bound to
                                            -- this row (N2R3-1); '{}' only on the SEASON aggregate
  step_deltas             jsonb NOT NULL DEFAULT '{}',  -- {step_key: new cap}; optional, same tx
  actor_owner_id          uuid NOT NULL REFERENCES owners(id),
  actor_session_id        uuid NOT NULL REFERENCES human_sessions(id),
  reason                  text NOT NULL CHECK (length(trim(reason)) BETWEEN 1 AND 500),
  idempotency_key         text NOT NULL UNIQUE,
  approved_at             timestamptz NOT NULL DEFAULT clock_timestamp(),  -- audit metadata only
  created_at              timestamptz NOT NULL DEFAULT now(),
  xact_id                 xid8 NOT NULL DEFAULT pg_current_xact_id(),
  UNIQUE (account_id, account_revision),   -- one strict chain per account (N2-4)
  UNIQUE (predecessor_id)                  -- a predecessor has at most one successor: no forks
);
CREATE TRIGGER account_cap_amendments_append_only BEFORE UPDATE OR DELETE ON account_cap_amendments
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['account_cap_amendments'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

-- 0009's integer-numbers guard calls md_jsonb_has_non_integer() unqualified, so its
-- body resolves names in the CALLING session's search_path — and it fires inside
-- md_apply_cap_amendment, whose SECURITY DEFINER pin (below) is pg_catalog-only.
-- Pin the guard's own path instead of weakening the definer pin (N2R2-3): the
-- trigger becomes self-contained wherever it fires, including pinned contexts and
-- commits under a caller's hostile session search_path (the deferred guard below).
ALTER FUNCTION public.md_forbid_non_integer_numbers() SET search_path = pg_catalog, public;

ALTER TABLE budget_accounts
  ADD COLUMN amendment_revision integer NOT NULL DEFAULT 0 CHECK (amendment_revision >= 0);

CREATE FUNCTION public.md_row_effective_cap(p_account_id uuid, p_fallback bigint)
  RETURNS bigint LANGUAGE sql STABLE AS $$
  SELECT COALESCE(
    (SELECT a.new_effective_micro_usd FROM public.account_cap_amendments a
      WHERE a.account_id = p_account_id
      ORDER BY a.account_revision DESC LIMIT 1),   -- serialized lineage order, never timestamps
    p_fallback) $$;
CREATE FUNCTION public.md_effective_cap(p_account_id uuid) RETURNS bigint LANGUAGE sql STABLE AS $$
  SELECT public.md_row_effective_cap(p_account_id,
    (SELECT b.cap_micro_usd FROM public.budget_accounts b WHERE b.id = p_account_id)) $$;

-- 0034 replaces 0032's committed-cap term (N2-2): the identical predicate, with the
-- middle term swapped for the amendment-aware effective cap. The trigger itself is
-- untouched. On INSERT no amendment can reference the new id yet, so the explicit
-- fallback (the row's own base cap) is exact; on UPDATE base caps are immutable.
-- Every reference is schema-qualified: this trigger fires inside md_apply_cap_
-- amendment's pg_catalog-only definer path (the amendment_revision UPDATE).
CREATE OR REPLACE FUNCTION public.md_budget_account_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v text; p record;
BEGIN
  v := (SELECT workflow_version FROM public.seasons WHERE id = NEW.season_id);
  IF NEW.scope_kind IN ('SEASON_SETUP','SEASON') AND v <> 'v3' THEN
    RAISE EXCEPTION 'season-scope budget accounts exist only for v3 seasons'
      USING ERRCODE='check_violation'; END IF;
  IF NEW.cap_micro_usd < 0 OR (NEW.scope_kind IN ('EPISODE','SEASON_RESEARCH')
      AND NEW.cap_micro_usd > 10000000) OR NEW.cap_micro_usd > 1000000000 THEN
    RAISE EXCEPTION 'cap out of range for scope kind' USING ERRCODE='check_violation'; END IF;
  IF NEW.reserved_outstanding_micro_usd + NEW.accrued_micro_usd + NEW.settled_micro_usd
     > public.md_row_effective_cap(NEW.id, NEW.cap_micro_usd) + NEW.overrun_micro_usd THEN
    RAISE EXCEPTION 'committed spend exceeds the effective cap unless recorded as overrun'
      USING ERRCODE='check_violation'; END IF;
  IF NEW.parent_account_id IS NOT NULL THEN
    SELECT scope_kind, season_id INTO p FROM public.budget_accounts WHERE id = NEW.parent_account_id;
    IF NEW.scope_kind NOT IN ('EPISODE','SEASON_SETUP') OR p.scope_kind <> 'SEASON'
       OR p.season_id <> NEW.season_id THEN
      RAISE EXCEPTION 'only a child account may reference its season''s SEASON account'
        USING ERRCODE='check_violation'; END IF;
  END IF;
  RETURN NEW;
END $$;

-- --- amendment guards -------------------------------------------------------------------------

-- 1. Human authority: a live session, owner match, server clock — and the actor owns
--    the account's season (N2-9). Qualified: fires inside the definer path (N2R2-3).
CREATE FUNCTION public.md_cap_amendment_requires_human_session() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  s record;
BEGIN
  NEW.approved_at := clock_timestamp();  -- audit time is server time, never caller-supplied
  SELECT hs.owner_id, hs.expires_at, hs.revoked_at, o.active
    INTO s
    FROM public.human_sessions hs JOIN public.owners o ON o.id = hs.owner_id
   WHERE hs.id = NEW.actor_session_id;
  IF NOT FOUND OR s.owner_id <> NEW.actor_owner_id OR NOT s.active
     OR s.revoked_at IS NOT NULL OR s.expires_at <= clock_timestamp() THEN
    RAISE EXCEPTION 'cap amendments require a live human owner session'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.season_owners so
      JOIN public.budget_accounts a ON a.season_id = so.season_id
     WHERE a.id = NEW.account_id AND so.owner_id = NEW.actor_owner_id) THEN
    RAISE EXCEPTION 'cap amendments require the actor to own the account''s season'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER cap_amendment_requires_human_session BEFORE INSERT ON account_cap_amendments
  FOR EACH ROW EXECUTE FUNCTION md_cap_amendment_requires_human_session();

-- 2. V3-only (AC-11/A-T9): V1 accounts can never be amended.
CREATE FUNCTION public.md_cap_amendment_v3_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT s.workflow_version FROM public.budget_accounts a JOIN public.seasons s ON s.id = a.season_id
       WHERE a.id = NEW.account_id) <> 'v3' THEN
    RAISE EXCEPTION 'v1 budget accounts cannot be amended' USING ERRCODE='check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER cap_amendment_v3_only BEFORE INSERT ON account_cap_amendments
  FOR EACH ROW EXECUTE FUNCTION md_cap_amendment_v3_only();

-- 3. Transaction identity is server-stamped, never trusted from the row (N2R2-6).
CREATE FUNCTION public.md_cap_amendment_xact_stamped() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.xact_id := pg_current_xact_id();
  RETURN NEW;
END $$;
CREATE TRIGGER cap_amendment_xact_stamped BEFORE INSERT ON account_cap_amendments
  FOR EACH ROW EXECUTE FUNCTION md_cap_amendment_xact_stamped();

-- 4. Deferred consistency against the transaction's final state (N2-2/N2R2-2/
--    N2R3-1/N2R3-3/N2R4-1). The prior tip was validated before insertion under the
--    function's locks; at commit the stored relationships are re-derived from the
--    row's OWN predecessor — never timestamps, UUIDs or the now-moved tip.
CREATE FUNCTION public.md_cap_amendment_consistent() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  account record; pred record; v_season uuid; v_kind text; v_sum bigint;
  v_allocated bigint; v_key text; v_value bigint; v_cap bigint; v_text text;
BEGIN
  SELECT * INTO account FROM public.budget_accounts WHERE id = NEW.account_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cap amendment references a missing account' USING ERRCODE='check_violation'; END IF;
  v_season := account.season_id;
  v_kind := account.scope_kind;

  -- Lineage, re-derived in SQL from the row's own predecessor.
  IF NEW.predecessor_id IS NULL THEN
    IF NEW.account_revision <> 1 THEN
      RAISE EXCEPTION 'first cap amendment must be revision 1' USING ERRCODE='check_violation'; END IF;
    -- A first amendment's old_effective is the BASE CAP (the row it chains onto
    -- is the account itself). Checking it here closes the privileged-write gap
    -- the sanctioned function's under-lock validation already covers (A2 fix1).
    IF NEW.old_effective_micro_usd <> account.cap_micro_usd THEN
      RAISE EXCEPTION 'a first cap amendment must state the account''s base cap as its old_effective'
        USING ERRCODE='check_violation'; END IF;
  ELSE
    SELECT * INTO pred FROM public.account_cap_amendments WHERE id = NEW.predecessor_id;
    IF NOT FOUND OR pred.account_id <> NEW.account_id
       OR NEW.account_revision <> pred.account_revision + 1
       OR NEW.old_effective_micro_usd <> pred.new_effective_micro_usd THEN
      RAISE EXCEPTION 'cap amendment lineage is broken' USING ERRCODE='check_violation'; END IF;
  END IF;
  -- The account's revision counter advanced to THIS row's revision (the
  -- sanctioned path advances it atomically with the insert; a direct INSERT
  -- that skips the advance leaves the account's amendment_revision behind).
  IF account.amendment_revision <> NEW.account_revision THEN
    RAISE EXCEPTION 'budget account amendment_revision must equal the tip amendment''s revision'
      USING ERRCODE='check_violation'; END IF;
  -- The row is the account's final tip (the UNIQUE constraints make a fork impossible).
  IF EXISTS (SELECT 1 FROM public.account_cap_amendments o
              WHERE o.account_id = NEW.account_id AND o.account_revision > NEW.account_revision) THEN
    RAISE EXCEPTION 'cap amendment is not the account''s tip' USING ERRCODE='check_violation'; END IF;
  -- Exactly one amendment per account per transaction (N2R2-2).
  IF EXISTS (SELECT 1 FROM public.account_cap_amendments o
              WHERE o.account_id = NEW.account_id AND o.xact_id = NEW.xact_id
                AND o.id <> NEW.id) THEN
    RAISE EXCEPTION 'only one cap amendment per account per transaction'
      USING ERRCODE='check_violation'; END IF;

  -- Commitment floor (SQL-side, N2-4) and the ancestor limit for child accounts.
  IF NEW.new_effective_micro_usd < account.reserved_outstanding_micro_usd
       + account.accrued_micro_usd + account.settled_micro_usd THEN
    RAISE EXCEPTION 'cap amendment may not lower the cap below committed spend'
      USING ERRCODE='check_violation'; END IF;
  IF account.parent_account_id IS NOT NULL THEN
    DECLARE parent record; BEGIN
      SELECT * INTO parent FROM public.budget_accounts WHERE id = account.parent_account_id;
      IF NEW.new_effective_micro_usd > public.md_effective_cap(parent.id)
         - ((parent.reserved_outstanding_micro_usd + parent.accrued_micro_usd
             + parent.settled_micro_usd)
            - (account.reserved_outstanding_micro_usd + account.accrued_micro_usd
               + account.settled_micro_usd)) THEN
        RAISE EXCEPTION 'child amendment exceeds the season envelope around its siblings'
          USING ERRCODE='check_violation'; END IF;
    END;
  END IF;

  -- Category evidence and final allocations. The SEASON aggregate (N2R4-1) stores
  -- '{}' for both fields and its category allocations are verified to stay zero;
  -- spending accounts capture the full locked baseline (N2R3-1).
  IF v_kind = 'SEASON' THEN
    IF NEW.category_deltas <> '{}'::jsonb OR NEW.category_baseline <> '{}'::jsonb THEN
      RAISE EXCEPTION 'a SEASON amendment carries no category deltas or baseline'
        USING ERRCODE='check_violation'; END IF;
    SELECT COALESCE(SUM(allocated_micro_usd), 0) INTO v_allocated
      FROM public.budget_category_allocations WHERE account_id = NEW.account_id;
    IF v_allocated <> 0 THEN
      RAISE EXCEPTION 'the SEASON aggregate''s category allocations must stay zero'
        USING ERRCODE='check_violation'; END IF;
  ELSE
    -- every delta is an integer naming a real category, and the deltas sum to new-old
    IF (SELECT count(*) FROM jsonb_each_text(NEW.category_deltas)
         WHERE value !~ '^-?[0-9]+$') > 0 THEN
      RAISE EXCEPTION 'cap amendment category deltas must be integers'
        USING ERRCODE='check_violation'; END IF;
    IF EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.category_deltas) k
                WHERE k NOT IN (SELECT category FROM public.budget_category_allocations
                                 WHERE account_id = NEW.account_id)) THEN
      RAISE EXCEPTION 'cap amendment names a category the account does not budget'
        USING ERRCODE='check_violation'; END IF;
    IF (SELECT COALESCE(SUM(value::bigint), 0) FROM jsonb_each_text(NEW.category_deltas))
       <> NEW.new_effective_micro_usd - NEW.old_effective_micro_usd THEN
      RAISE EXCEPTION 'cap amendment category deltas must sum to the effective-cap change'
        USING ERRCODE='check_violation'; END IF;
    -- the baseline covers every category of the account exactly once with integers
    IF (SELECT count(*) FROM jsonb_each_text(NEW.category_baseline)
         WHERE value !~ '^-?[0-9]+$') > 0
       OR (SELECT count(*) FROM jsonb_object_keys(NEW.category_baseline))
          <> (SELECT count(*) FROM public.budget_category_allocations WHERE account_id = NEW.account_id)
       OR EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.category_baseline) k
                   WHERE k NOT IN (SELECT category FROM public.budget_category_allocations
                                    WHERE account_id = NEW.account_id)) THEN
      RAISE EXCEPTION 'cap amendment baseline must cover every category exactly once'
        USING ERRCODE='check_violation'; END IF;
    -- apply-once evidence (N2R3-1): every category's final allocation equals the
    -- stored baseline plus its delta — a skipped or doubled zero-net redistribution
    -- (a +x/-x pair) refuses where the sum alone would pass (N2R2-2).
    FOR v_key, v_text IN SELECT key, value FROM jsonb_each_text(NEW.category_baseline) LOOP
      SELECT allocated_micro_usd INTO v_allocated
        FROM public.budget_category_allocations WHERE account_id = NEW.account_id AND category = v_key;
      IF v_allocated <> v_text::bigint
                          + COALESCE((NEW.category_deltas ->> v_key)::bigint, 0) THEN
        RAISE EXCEPTION 'cap amendment category deltas were not applied exactly once'
          USING ERRCODE='check_violation'; END IF;
    END LOOP;
    -- the CostPolicy invariant: the final allocations sum to the new effective cap
    SELECT COALESCE(SUM(allocated_micro_usd), 0) INTO v_allocated
      FROM public.budget_category_allocations WHERE account_id = NEW.account_id;
    IF v_allocated <> NEW.new_effective_micro_usd THEN
      RAISE EXCEPTION 'category allocations must sum to the new effective cap'
        USING ERRCODE='check_violation'; END IF;
  END IF;

  -- Step application and aggregate bounds — deferred, never row-time (N2R3-3): a
  -- valid multi-step reduction crosses the new total at the first step update and
  -- only the completed state is a sound witness.
  IF (SELECT count(*) FROM jsonb_each_text(NEW.step_deltas)
       WHERE value !~ '^-?[0-9]+$') > 0 THEN
    RAISE EXCEPTION 'cap amendment step deltas must be integers'
      USING ERRCODE='check_violation'; END IF;
  IF EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.step_deltas) k
              WHERE (v_kind = 'SEASON_SETUP' AND k NOT IN
                     ('step_01','step_02','step_03','step_04','step_10','launch'))
                 OR (v_kind = 'SEASON' AND k NOT IN
                     ('step_05','step_06','step_07','step_08','step_09','episode_production'))
                 OR (v_kind NOT IN ('SEASON_SETUP','SEASON'))) THEN
    RAISE EXCEPTION 'cap amendment step deltas must name steps the account kind owns'
      USING ERRCODE='check_violation'; END IF;
  FOR v_key, v_text IN SELECT key, value FROM jsonb_each_text(NEW.step_deltas) LOOP
    v_value := v_text::bigint;
    SELECT cap_micro_usd INTO v_cap
      FROM public.budget_steps WHERE season_id = v_season AND step_key = v_key;
    IF NOT FOUND OR v_cap <> v_value THEN
      RAISE EXCEPTION 'cap amendment step delta not applied exactly once'
        USING ERRCODE='check_violation'; END IF;
  END LOOP;
  IF v_kind = 'SEASON_SETUP' THEN
    SELECT COALESCE(SUM(cap_micro_usd), 0) INTO v_sum FROM public.budget_steps
     WHERE season_id = v_season
       AND step_key IN ('step_01','step_02','step_03','step_04','step_10','launch');
    IF v_sum > NEW.new_effective_micro_usd THEN
      RAISE EXCEPTION 'setup step caps exceed the setup effective cap'
        USING ERRCODE='check_violation'; END IF;
  END IF;
  IF EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.step_deltas) k
              WHERE k IN ('step_05','step_06','step_07','step_08','step_09',
                          'episode_production')) THEN
    SELECT COALESCE(SUM(cap_micro_usd), 0) INTO v_sum FROM public.budget_steps
     WHERE season_id = v_season AND step_key IN
       ('step_05','step_06','step_07','step_08','step_09');
    DECLARE envelope bigint; BEGIN
      SELECT cap_micro_usd INTO envelope FROM public.budget_steps
       WHERE season_id = v_season AND step_key = 'episode_production';
      IF NOT FOUND OR v_sum > envelope THEN
        RAISE EXCEPTION 'production step caps exceed the episode_production envelope'
          USING ERRCODE='check_violation'; END IF;
    END;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER cap_amendment_consistent AFTER INSERT ON account_cap_amendments
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION md_cap_amendment_consistent();

-- Step caps move only inside the transaction that recorded an approved amendment
-- naming the step AND the exact approved value (row-time same-transaction/scope/
-- exact-value matching only — N2R2-6; the aggregate bounds live in the deferred
-- guard, never here — N2R3-3). Initial caps are INSERTs and are untouched.
CREATE FUNCTION public.budget_steps_cap_amendment_only() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_kind text;
BEGIN
  IF NEW.cap_micro_usd IS NOT DISTINCT FROM OLD.cap_micro_usd THEN
    RETURN NEW;  -- counter/revision updates pass untouched
  END IF;
  v_kind := CASE WHEN NEW.step_key IN ('step_01','step_02','step_03','step_04','step_10','launch')
                 THEN 'SEASON_SETUP'
                WHEN NEW.step_key IN ('step_05','step_06','step_07','step_08','step_09',
                                      'episode_production')
                 THEN 'SEASON' END;
  IF v_kind IS NULL THEN
    RAISE EXCEPTION 'unknown budget step' USING ERRCODE='check_violation'; END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.account_cap_amendments a
      JOIN public.budget_accounts b ON b.id = a.account_id
     WHERE a.xact_id = pg_current_xact_id()
       AND b.season_id = NEW.season_id
       AND b.scope_kind = v_kind
       AND (a.step_deltas ->> NEW.step_key) = NEW.cap_micro_usd::text) THEN
    RAISE EXCEPTION 'budget step caps move only inside the transaction that recorded an '
      'approved amendment naming the step and its exact value'
      USING ERRCODE='check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER budget_steps_cap_amendment_only BEFORE UPDATE ON budget_steps
  FOR EACH ROW EXECUTE FUNCTION budget_steps_cap_amendment_only();

-- --- the sanctioned write path (§5; N2R2-3) ----------------------------------------------------
-- SECURITY DEFINER, pinned search_path, every reference schema-qualified: the
-- function-only INSERT boundary for account_cap_amendments.

CREATE FUNCTION public.md_apply_cap_amendment(
  p_account_id uuid, p_predecessor_id uuid, p_old_effective bigint, p_new_effective bigint,
  p_category_deltas jsonb, p_step_deltas jsonb, p_actor_owner_id uuid, p_actor_session_id uuid,
  p_reason text, p_idempotency_key text, p_amendment_id uuid
) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $fn$
DECLARE
  v_season uuid; v_version text; v_found int; v_acct record; v_parent uuid;
  v_tip_id uuid; v_tip_rev integer; v_tip_new bigint; v_rev integer; v_old bigint;
  v_committed bigint; v_baseline jsonb; v_key text; v_text text; v_value bigint;
BEGIN
  p_category_deltas := COALESCE(p_category_deltas, '{}'::jsonb);
  p_step_deltas := COALESCE(p_step_deltas, '{}'::jsonb);
  -- immutable identity first (§3.2), then the verified mutex (N2R2-1)
  SELECT a.season_id, s.workflow_version INTO v_season, v_version
    FROM public.budget_accounts a JOIN public.seasons s ON s.id = a.season_id
   WHERE a.id = p_account_id;
  IF v_season IS NULL THEN
    RAISE EXCEPTION 'budget account not found' USING ERRCODE='no_data_found'; END IF;
  IF v_version <> 'v3' THEN
    RAISE EXCEPTION 'v1 budget accounts cannot be amended' USING ERRCODE='check_violation'; END IF;
  SELECT 1 INTO STRICT v_found FROM public.season_budget_mutex WHERE season_id = v_season
    FOR UPDATE;  -- a missing mutex row RAISES, never a silent pass (N2R2-1)

  -- kind/attachment re-read UNDER the mutex (N2R2-1; the SQL branch matches the
  -- Python helper exactly — N2R3-4)
  SELECT scope_kind, parent_account_id INTO v_acct
    FROM public.budget_accounts WHERE id = p_account_id;
  IF v_acct.scope_kind = 'SEASON' THEN
    v_parent := NULL;               -- the aggregate account has no parent, by design
  ELSIF v_acct.parent_account_id IS NOT NULL THEN
    v_parent := v_acct.parent_account_id;      -- attached child: lock its CURRENT parent
    PERFORM 1 FROM public.budget_accounts WHERE id = v_parent FOR UPDATE;
  ELSIF v_acct.scope_kind = 'SEASON_SETUP'
        AND NOT EXISTS (SELECT 1 FROM public.budget_accounts WHERE season_id = v_season
                        AND scope_kind = 'SEASON') THEN
    v_parent := NULL;               -- ONLY a pre-LOCK SEASON_SETUP may lack a parent
  ELSE
    RAISE EXCEPTION 'budget hierarchy detached' USING ERRCODE='check_violation';
  END IF;

  -- the account, its commitment and the amendment tip under the locks; the PRIOR tip
  -- is validated here (N2R2-2): predecessor = tip (NULL only when no tip),
  -- old_effective = tip.new_effective else the base cap.
  SELECT reserved_outstanding_micro_usd + accrued_micro_usd + settled_micro_usd
    INTO v_committed FROM public.budget_accounts WHERE id = p_account_id FOR UPDATE;
  SELECT id, account_revision, new_effective_micro_usd
    INTO v_tip_id, v_tip_rev, v_tip_new
    FROM public.account_cap_amendments WHERE account_id = p_account_id
    ORDER BY account_revision DESC LIMIT 1 FOR UPDATE;
  v_rev := COALESCE(v_tip_rev, 0) + 1;
  v_old := COALESCE(v_tip_new, (SELECT cap_micro_usd FROM public.budget_accounts
                                 WHERE id = p_account_id));
  IF COALESCE(v_tip_id::text, '') <> COALESCE(p_predecessor_id::text, '')
     OR p_old_effective <> v_old THEN
    RAISE EXCEPTION 'stale amendment revision: expected predecessor % and old_effective %',
      v_tip_id, v_old USING ERRCODE='raise_exception';
  END IF;
  IF p_new_effective < v_committed THEN
    RAISE EXCEPTION 'cap amendment may not lower the cap below committed spend'
      USING ERRCODE='check_violation'; END IF;
  IF v_parent IS NOT NULL THEN
    DECLARE p record; BEGIN
      SELECT * INTO p FROM public.budget_accounts WHERE id = v_parent;
      IF p_new_effective > public.md_effective_cap(v_parent)
         - ((p.reserved_outstanding_micro_usd + p.accrued_micro_usd + p.settled_micro_usd)
            - v_committed) THEN
        RAISE EXCEPTION 'child amendment exceeds the season envelope around its siblings'
          USING ERRCODE='check_violation'; END IF;
    END;
  END IF;

  -- the §6-#7 tail: named steps (family block), then categories; the baseline is
  -- captured HERE, under these locks, BEFORE any delta is applied (N2R3-1).
  -- LOCK-ORDER v1.3 rank 7b: every multi-row lock query in this rank — these
  -- included — carries an ORDER BY matching the rank's stated order (A2R-6).
  IF p_step_deltas IS NOT NULL AND p_step_deltas <> '{}'::jsonb THEN
    PERFORM 1 FROM public.budget_steps s
      WHERE s.season_id = v_season
        AND s.step_key IN (SELECT jsonb_object_keys(p_step_deltas))
      ORDER BY s.step_key FOR UPDATE;
  END IF;
  PERFORM 1 FROM public.budget_category_allocations WHERE account_id = p_account_id
    ORDER BY category FOR UPDATE;
  IF v_acct.scope_kind = 'SEASON' THEN
    IF COALESCE(p_category_deltas, '{}'::jsonb) <> '{}'::jsonb THEN
      RAISE EXCEPTION 'a SEASON amendment carries no category deltas' USING ERRCODE='check_violation';
    END IF;
    v_baseline := '{}'::jsonb;  -- N2R4-1: the aggregate never captures a baseline
  ELSE
    IF (SELECT COALESCE(SUM(value::bigint), 0) FROM jsonb_each_text(p_category_deltas))
       <> p_new_effective - v_old THEN
      RAISE EXCEPTION 'cap amendment category deltas must sum to the effective-cap change'
        USING ERRCODE='check_violation'; END IF;
    SELECT COALESCE(jsonb_object_agg(category, allocated_micro_usd), '{}'::jsonb)
      INTO v_baseline FROM public.budget_category_allocations WHERE account_id = p_account_id;
  END IF;

  -- the amendment row FIRST (guards 1-3 authenticate and stamp; guard 4 proves
  -- the final state deferred), then the account's revision advance and the delta
  -- application — each step UPDATE passes the row guard precisely because THIS
  -- transaction's amendment row now names it (N2R2-6); the aggregate bounds are
  -- proven deferred against the completed state — N2R3-3.
  INSERT INTO public.account_cap_amendments (
      id, account_id, predecessor_id, account_revision, old_effective_micro_usd,
      new_effective_micro_usd, category_deltas, category_baseline, step_deltas,
      actor_owner_id, actor_session_id, reason, idempotency_key)
    VALUES (p_amendment_id, p_account_id, p_predecessor_id, v_rev, v_old,
      p_new_effective, p_category_deltas, v_baseline, p_step_deltas,
      p_actor_owner_id, p_actor_session_id, p_reason, p_idempotency_key);
  UPDATE public.budget_accounts SET amendment_revision = v_rev, updated_at = clock_timestamp()
   WHERE id = p_account_id;

  -- apply ONCE: one UPDATE per named key.
  FOR v_key, v_text IN SELECT key, value FROM jsonb_each_text(p_step_deltas) LOOP
    UPDATE public.budget_steps SET cap_micro_usd = v_text::bigint, updated_at = clock_timestamp()
     WHERE season_id = v_season AND step_key = v_key;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'cap amendment names a step the season does not budget'
        USING ERRCODE='check_violation'; END IF;
  END LOOP;
  FOR v_key, v_text IN SELECT key, value FROM jsonb_each_text(p_category_deltas) LOOP
    UPDATE public.budget_category_allocations
       SET allocated_micro_usd = allocated_micro_usd + v_text::bigint,
           revision = revision + 1
     WHERE account_id = p_account_id AND category = v_key;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'cap amendment names a category the account does not budget'
        USING ERRCODE='check_violation'; END IF;
  END LOOP;
  RETURN v_rev;
END $fn$;

-- --- the runtime role (N2R2-3/N2R3-2): SELECT/UPDATE on the working tables and
-- EXECUTE on the function — nothing that carries table INSERT.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'md_runtime') THEN
    CREATE ROLE md_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END $$;
REVOKE INSERT, UPDATE, DELETE ON public.account_cap_amendments FROM PUBLIC;
REVOKE INSERT, UPDATE, DELETE ON public.account_cap_amendments FROM md_runtime;
GRANT SELECT ON public.account_cap_amendments TO md_runtime;
GRANT SELECT, UPDATE ON public.budget_accounts TO md_runtime;
GRANT SELECT, UPDATE ON public.budget_steps TO md_runtime;
GRANT SELECT, UPDATE ON public.budget_category_allocations TO md_runtime;
GRANT EXECUTE ON FUNCTION public.md_apply_cap_amendment(
  uuid, uuid, bigint, bigint, jsonb, jsonb, uuid, uuid, text, text, uuid) TO md_runtime;

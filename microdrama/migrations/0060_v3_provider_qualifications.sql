-- 0060 (A6c §6; spec §9.2.4): the provider qualification record.
--
-- One append-only table: a qualification is a fact, written by the operator-approved
-- qualification procedure (A0 §7 — never by A6c code), named per provider and bound to
-- the exact configuration it covered (a 64-hex sha256 over the provider's composed
-- configuration parameters). Supersession is by INSERTION, never by update: a
-- re-qualification adds a row; the reader (S/pipeline/production.py) resolves an identity
-- (provider, configuration_hash) to its greatest (qualified_at, id) row, which must
-- satisfy qualified_at <= now < expires_at — an expired qualification is refused exactly
-- like a missing one (A-T15).
--
-- Guards per the M/0017 pattern: md_immutable_columns on every column (nothing is
-- mutable), md_forbid_mutation on DELETE/TRUNCATE, md_forbid_non_integer_numbers on
-- INSERT OR UPDATE. The table has no numeric or jsonb column, so the integer-numbers
-- guard is vacuously satisfied — it is installed anyway for pattern consistency
-- (recorded in the A6c build report).

CREATE TABLE provider_qualifications (
  id                 uuid PRIMARY KEY,
  schema_version     text NOT NULL DEFAULT '1.0',
  provider           text NOT NULL CHECK (provider ~ '^[a-z][a-z0-9_.\-]{1,60}$'),
  configuration_hash text NOT NULL CHECK (configuration_hash ~ '^[0-9a-f]{64}$'),
  evidence_ref       text NOT NULL CHECK (length(evidence_ref) BETWEEN 1 AND 200),
  qualified_at       timestamptz NOT NULL,
  expires_at         timestamptz NOT NULL,
  CHECK (expires_at > qualified_at)
);
CREATE TRIGGER provider_qualifications_identity_immutable BEFORE UPDATE
  ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
    'id','provider','configuration_hash','evidence_ref','qualified_at','expires_at');
CREATE TRIGGER provider_qualifications_no_delete BEFORE DELETE ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER provider_qualifications_no_truncate BEFORE TRUNCATE ON provider_qualifications
  FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation();
CREATE TRIGGER provider_qualifications_integer_numbers BEFORE INSERT OR UPDATE
  ON provider_qualifications
  FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers();
CREATE INDEX provider_qualifications_identity
  ON provider_qualifications (provider, configuration_hash, qualified_at DESC);

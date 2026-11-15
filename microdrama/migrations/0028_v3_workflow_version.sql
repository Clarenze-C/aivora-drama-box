-- 0028 (A1 §2.1): the workflow discriminator.
--
-- Every season carries its workflow version; episodes and jobs derive theirs through
-- episodes.season_id / jobs.season_id (no second column). The default backfills every
-- existing row to 'v1'. The version is immutable, and episodes can never be re-parented
-- (AC-5) — approved_scope_hash already ties an episode to its season; this pins the FK.

ALTER TABLE seasons
  ADD COLUMN workflow_version text NOT NULL DEFAULT 'v1'
    CHECK (workflow_version IN ('v1','v3'));

CREATE TRIGGER seasons_workflow_version_immutable BEFORE UPDATE ON seasons
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('workflow_version');

-- AC-5: episodes can never be re-parented.
CREATE TRIGGER episodes_season_immutable BEFORE UPDATE ON episodes
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('season_id');

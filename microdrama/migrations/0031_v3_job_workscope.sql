-- 0031 (A1 §2.4): job work scope, alert dismissals, the track_waits view.
--
-- jobs carries the V3 work-scope identity beside the UNIQUE semantic_key: track
-- (planning/production/release), extension_id, logical_work_id and replaces_job_id —
-- the replacement identity (AR-4). track is NULL for every V1 job; the discriminator
-- is the resolved season's workflow_version, never the nullable column. Scope is
-- immutable after insert (identity trigger + the V3-conditional season/episode guard,
-- N1R-5); the complete work-scope replay comparison (V3-only) lives in JobService.
-- alert_dismissals only flip visibility (canonical subject representation, N1-11/
-- N1R-6); track_waits derives every wait from durable state (spec §3).

ALTER TABLE jobs
  ADD COLUMN track           text CHECK (track IN ('planning','production','release')),
  ADD COLUMN extension_id    uuid REFERENCES season_extensions(id),
  ADD COLUMN logical_work_id text,
  ADD COLUMN replaces_job_id uuid REFERENCES jobs(id),
  ADD CHECK ((track IS NULL) = (logical_work_id IS NULL)),
  ADD CHECK (replaces_job_id IS NULL OR track IS NOT NULL),
  ADD CHECK (extension_id IS NULL OR track IS NOT NULL);
CREATE TRIGGER jobs_workscope_immutable BEFORE UPDATE ON jobs
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('track','extension_id','logical_work_id',
                                                     'replaces_job_id');
-- N1R-5: season/episode scope is immutable for V3 jobs; V1 UPDATE paths are unaffected.
CREATE FUNCTION md_v3_job_scope_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.track IS NOT NULL
     AND (NEW.season_id IS DISTINCT FROM OLD.season_id
          OR NEW.episode_id IS DISTINCT FROM OLD.episode_id) THEN
    RAISE EXCEPTION 'v3 job season/episode scope is immutable'
      USING ERRCODE='check_violation', CONSTRAINT='jobs_v3_scope_immutable'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER jobs_v3_scope_immutable BEFORE UPDATE ON jobs
  FOR EACH ROW EXECUTE FUNCTION md_v3_job_scope_immutable();
CREATE INDEX jobs_workscope_idx ON jobs (season_id, track) WHERE track IS NOT NULL;
CREATE INDEX jobs_logical_work_idx ON jobs (logical_work_id) WHERE logical_work_id IS NOT NULL;

CREATE TABLE alert_dismissals (
  id                   uuid PRIMARY KEY,
  schema_version       text NOT NULL DEFAULT '1.0',
  season_id            uuid NOT NULL REFERENCES seasons(id),
  episode_id           uuid REFERENCES episodes(id),
  extension_id         uuid REFERENCES season_extensions(id),
  track                text NOT NULL CHECK (track IN ('planning','production','release')),
  alert_kind           text NOT NULL CHECK (alert_kind IN ('BLOCKED_RECONCILE','BLOCKED_FAILED',
                                   'BLOCKED_OVERRUN','WAITING_QUOTA','WAITING_PROVIDER','WAITING_BUDGET',
                                   'CANCELLED')),
  subject_job_id       uuid,
  subject_operation_id uuid,
  actor_owner_id       uuid NOT NULL REFERENCES owners(id),
  actor_session_id     uuid NOT NULL REFERENCES human_sessions(id),
  reason               text,
  created_at           timestamptz NOT NULL DEFAULT now(),
  -- N1-11/N1R-6: one canonical subject representation — scope alert (both NULL), job
  -- alert (job only), or operation alert (operation set and job ALWAYS NULL: display
  -- context is derived through provider_operations, never stored).
  CHECK ( (subject_job_id IS NULL AND subject_operation_id IS NULL)
       OR (subject_job_id IS NOT NULL AND subject_operation_id IS NULL)
       OR (subject_operation_id IS NOT NULL AND subject_job_id IS NULL) )
);
CREATE UNIQUE INDEX alert_dismissals_one_per_subject ON alert_dismissals
  (season_id, COALESCE(episode_id,'00000000-0000-0000-0000-000000000000'::uuid),
   COALESCE(extension_id,'00000000-0000-0000-0000-000000000000'::uuid), track, alert_kind,
   COALESCE(subject_job_id,'00000000-0000-0000-0000-000000000000'::uuid),
   COALESCE(subject_operation_id,'00000000-0000-0000-0000-000000000000'::uuid));
CREATE TRIGGER alert_dismissals_append_only BEFORE UPDATE OR DELETE ON alert_dismissals
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- N1-4: the last new table gets the same catalog guards — a 0026-style DO loop.
DO $$ DECLARE table_name text; BEGIN
 FOREACH table_name IN ARRAY ARRAY['alert_dismissals'] LOOP
  EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION md_forbid_mutation()',table_name||'_no_truncate',table_name);
  EXECUTE format('CREATE TRIGGER %I BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION md_forbid_non_integer_numbers()',table_name||'_integer_numbers',table_name);
 END LOOP;
END $$;

-- track_waits (spec §3 + AR-4, fixes N1-1/N1-9/N1-10/N1-11): every current wait of a
-- V3 scope, derived — several waits show together; a dismissal only marks dismissed.
CREATE VIEW track_waits AS
-- N1R-1: RECURSIVE is required — the repl CTE references itself; every wait_rows
-- branch projects the same nine columns (season, episode, extension, track, kind,
-- effective_at, job, operation, cause).
WITH RECURSIVE v3_jobs AS (
  SELECT j.id AS job_id, j.season_id, j.episode_id, j.extension_id, j.track, j.status,
         j.defer_reason, j.run_after, j.created_at, j.logical_work_id, j.replaces_job_id, j.input,
         COALESCE(x.content_revision, et.content_revision, st.content_revision) AS fence
    FROM jobs j
    JOIN seasons s ON s.id = j.season_id AND s.workflow_version = 'v3'
    LEFT JOIN season_extensions x ON x.id = j.extension_id    -- extension jobs use the extension fence
    LEFT JOIN episode_tracks et ON et.episode_id = j.episode_id
    LEFT JOIN season_tracks st ON st.season_id = j.season_id
   WHERE j.track IS NOT NULL
),
stale AS (   -- a job pinned below its scope's current fence is not current authority
  SELECT job_id FROM v3_jobs
   WHERE (input->>'expected_content_revision') IS NOT NULL
     AND (input->>'expected_content_revision')::bigint < fence
),
repl(root_id, job_id) AS (   -- transitive replacement chain per logical work (validated links)
  SELECT f.job_id, r.job_id FROM v3_jobs f JOIN v3_jobs r ON r.replaces_job_id = f.job_id
   WHERE f.logical_work_id IS NOT NULL
  UNION ALL
  SELECT p.root_id, r.job_id FROM repl p JOIN v3_jobs r ON r.replaces_job_id = p.job_id
),
wait_rows AS (
  SELECT season_id, episode_id, extension_id, track,
         CASE defer_reason
           WHEN 'QUOTA_5H' THEN 'WAITING_QUOTA'  WHEN 'PACE_WEEK' THEN 'WAITING_QUOTA'
           WHEN 'QUOTA_UNREADABLE' THEN 'WAITING_QUOTA' WHEN 'CONCURRENCY' THEN 'WAITING_QUOTA'
           WHEN 'BUDGET' THEN 'WAITING_BUDGET'
           WHEN 'GATEWAY_UNAVAILABLE' THEN 'WAITING_PROVIDER'
           WHEN 'PROVIDER_RATE_LIMITED' THEN 'WAITING_PROVIDER'
           WHEN 'RATE_LIMITED' THEN 'WAITING_PROVIDER' END AS wait_kind,
         run_after AS effective_at, job_id, NULL::uuid AS operation_id, defer_reason AS cause
    FROM v3_jobs
   WHERE status = 'RETRY_WAIT' AND defer_reason IS NOT NULL
     AND defer_reason IN ('QUOTA_5H','PACE_WEEK','QUOTA_UNREADABLE','CONCURRENCY','BUDGET',
                          'GATEWAY_UNAVAILABLE','PROVIDER_RATE_LIMITED','RATE_LIMITED')
     AND job_id NOT IN (SELECT job_id FROM stale)
  UNION ALL
  SELECT season_id, episode_id, extension_id, track, 'BLOCKED_RECONCILE', NULL, job_id, NULL,
         'needs_reconciliation'
    FROM v3_jobs WHERE status = 'NEEDS_RECONCILIATION' AND job_id NOT IN (SELECT job_id FROM stale)
  UNION ALL
  -- Operation alerts key on operation identity only (N1-11); job context is display data.
  SELECT j.season_id, j.episode_id, j.extension_id, j.track, 'BLOCKED_RECONCILE', NULL,
         NULL::uuid, po.id, 'operation_unresolved'
    FROM provider_operations po JOIN jobs j ON j.id = po.job_id
    JOIN seasons s ON s.id = j.season_id AND s.workflow_version = 'v3'
   WHERE po.state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING','UNKNOWN') AND j.track IS NOT NULL
  UNION ALL
  SELECT f.season_id, f.episode_id, f.extension_id, f.track, 'BLOCKED_FAILED', NULL, f.job_id, NULL,
         'failed_terminal'
    FROM v3_jobs f
   WHERE f.status = 'FAILED' AND f.logical_work_id IS NOT NULL
     AND f.job_id NOT IN (SELECT job_id FROM stale)
     AND NOT EXISTS (SELECT 1 FROM repl p JOIN v3_jobs r ON r.job_id = p.job_id
                      WHERE p.root_id = f.job_id AND r.status = 'SUCCEEDED'
                        AND r.season_id = f.season_id
                        AND r.episode_id IS NOT DISTINCT FROM f.episode_id
                        AND r.extension_id IS NOT DISTINCT FROM f.extension_id
                        AND r.track = f.track
                        AND (r.input->>'expected_content_revision')::bigint
                            >= COALESCE((f.input->>'expected_content_revision')::bigint, 0))
  UNION ALL
  SELECT st.season_id, NULL::uuid, NULL::uuid, 'planning', 'CANCELLED', st.cancelled_at, NULL, NULL,
         'season_cancelled'
    FROM season_tracks st WHERE st.cancelled_at IS NOT NULL
  UNION ALL
  SELECT e.season_id, et.episode_id, NULL::uuid, t.track, 'CANCELLED', et.cancelled_at, NULL, NULL,
         'episode_cancelled'
    FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id
    CROSS JOIN (VALUES ('production'),('release')) AS t(track)
   WHERE et.cancelled_at IS NOT NULL
)
SELECT w.season_id, w.episode_id, w.extension_id, w.track, w.wait_kind, w.effective_at, w.job_id,
       w.operation_id, w.cause, (d.id IS NOT NULL) AS dismissed
  FROM wait_rows w
  LEFT JOIN alert_dismissals d
    ON d.season_id = w.season_id AND d.track = w.track AND d.alert_kind = w.wait_kind
   AND d.episode_id IS NOT DISTINCT FROM w.episode_id
   AND d.extension_id IS NOT DISTINCT FROM w.extension_id
   AND d.subject_job_id IS NOT DISTINCT FROM w.job_id
   AND d.subject_operation_id IS NOT DISTINCT FROM w.operation_id;

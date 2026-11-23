"""Fresh create, upgrade, restart round trip and drift protection (T003)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest

from microdrama.contracts.errors import Conflict, DuplicateSemanticKey
from microdrama.contracts.examples import asset_descriptor, v2_episode_pack, v2_season_story_ledger
from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence import (
    Database,
    FilesystemObjectStore,
    get_asset,
    migrate,
    register_asset,
    status,
)
from microdrama.persistence.db import jsonb, translate_db_error
from microdrama.persistence.migrate import MIGRATIONS_DIR, MigrationError, discover
from microdrama.testing.seed import seed_episode, seed_season
from microdrama.testing.services import EphemeralPostgres

pytestmark = pytest.mark.db

EXPECTED_TABLES = {
    "owners",
    "human_sessions",
    "service_credentials",
    "jobs",
    "llm_invocations",
    "llm_invocation_attempts",
    "quota_observations",
    "aggregate_sequences",
    "domain_events",
    "event_dispatches",
    "event_consumptions",
    "idempotency_records",
    "provider_operations",
    # A1 (0028-0031)
    "season_tracks",
    "episode_tracks",
    "season_extensions",
    "gate_activations",
    "gate_activation_events",
    "season_revision_notes",
    "alert_dismissals",
    "webhook_events",
    "manual_interventions",
    "seasons",
    "season_owners",
    "season_proposals",
    "canon_versions",
    "episodes",
    "scripts",
    "shot_manifests",
    "characters",
    "voices",
    "reference_versions",
    "approval_events",
    "feedback_events",
    "identity_locks",
    "identity_lock_assets",
    "preference_rules",
    "budget_accounts",
    "budget_category_allocations",
    "budget_transfers",
    "reservations",
    "charges",
    "cost_allocations",
    "cost_overruns",
    "pod_leases",
    "pod_usage_intervals",
    "assets",
    "asset_lineage",
    "edit_manifests",
    "caption_tracks",
    "hook_experiments",
    "hook_exposures",
    "qa_observations",
    "qa_findings",
    "repair_plans",
    "release_packages",
    "platform_posts",
    "metadata_versions",
    "community_events",
    "management_actions",
    "membership_catalog",
    "entitlement_links",
    "performance_snapshots",
    "qualification_runs",
    "credential_refs",
    "capability_registry",
    "rights_registry",
    "preset_registry",
    "policy_versions",
    "schema_migrations",
    "v2_contract_documents",
    "runpod_billing_period_evidence",
    "runpod_billing_query_skipped_buckets",
    "benchmark_experiments",
    "benchmark_samples",
    "benchmark_seals",
    "benchmark_authorizations",
    "benchmark_acquisitions",
    "benchmark_dispatch_slots",
    "benchmark_reservation_links",
    "benchmark_uploads",
    "benchmark_screenings",
    "benchmark_billing_evidence",
    # A2 (0032-0034)
    "season_budget_mutex",
    "budget_steps",
    "account_cap_amendments",
    # A3 (0035)
    "stale_artifacts",
    # A4 (0036)
    "amendments",
    "approval_supersessions",
    # A6a (0040)
    "notification_intents",
    "notification_attempts",
    # A6b (0050)
    "scheduler_ticks",
    "scheduler_firings",
    "scheduler_effect_intents",
    # A6c (0060)
    "provider_qualifications",
    # B1 (0080-0083)
    "v3_story_documents",
    "v3_generation_rounds",
    "v3_llm_prompts",
    "v3_episode_story_bindings",
}


def _tables(dsn: str) -> set[str]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    return {r[0] for r in rows}


def _fresh_db(server_dsn: str) -> str:
    name = f"md_mig_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(server_dsn, autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{name}"')
    return psycopg.conninfo.make_conninfo(server_dsn, dbname=name)


def test_fresh_create_has_every_entity_group(pg_server_dsn: str) -> None:
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn) == [m.version for m in discover()]
    assert EXPECTED_TABLES <= _tables(dsn)
    assert all(state == "APPLIED" for _, _, state in status(dsn))
    assert migrate(dsn) == []  # idempotent re-run


def test_upgrade_preserves_existing_data(pg_server_dsn: str) -> None:
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0002") == ["0001", "0002"]
    with Database(dsn) as db, db.transaction() as tx:
        season_id = seed_season(tx)
        episode_id = seed_episode(tx, season_id)
    assert migrate(dsn) == [m.version for m in discover() if m.version > "0002"]
    with Database(dsn) as db, db.transaction() as tx:
        assert (
            tx.fetchval("SELECT season_id FROM episodes WHERE id = %s", (episode_id,)) == season_id
        )
        tx.execute(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd) "
            "VALUES (%s, 'EPISODE', %s, %s, 10000000)",
            (uuid.uuid4(), season_id, episode_id),
        )


def test_v2_contract_document_migration_and_json_readback(pg_server_dsn: str) -> None:
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0018")[-1] == "0018"
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT to_regclass('v2_contract_documents')").fetchone()[0] is None
    assert migrate(dsn) == [
        "0019",
        "0020",
        "0021",
        "0022",
        "0023",
        "0024",
        "0025",
        "0026",
        "0027",
        "0028",
        "0029",
        "0030",
        "0031",
        "0032",
        "0033",
        "0034",
        "0035",
        "0036",
        "0040",
        "0050",
        "0060",
        "0070",
        "0080",
        "0081",
        "0082",
        "0083",
    ]
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT to_regclass('approved_slot_metadata')").fetchone()[0]
        assert conn.execute("SELECT to_regclass('release_approval_manifests')").fetchone()[0]
        assert "release_manifest_hash" in {
            row[0]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'approval_events'"
            ).fetchall()
        }
    record = v2_episode_pack()
    body = record.model_dump(mode="json")
    body_hash = canonical_hash(record)
    with psycopg.connect(dsn) as conn:
        conn.execute(
            """INSERT INTO v2_contract_documents
               (contract_type, record_id, version, payload, payload_sha256,
                rights_route_id, rights_version, valid_from, current)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true)""",
            (
                "EpisodePack",
                record.record_id,
                record.version,
                psycopg.types.json.Jsonb(body),
                body_hash,
                "original-fiction",
                1,
                record.valid_from,
            ),
        )
        stored = conn.execute(
            "SELECT payload, payload_sha256 FROM v2_contract_documents WHERE record_id = %s",
            (record.record_id,),
        ).fetchone()
        readback = type(record).model_validate(stored[0])
        assert stored[1] == canonical_hash(readback) == body_hash
        assert readback == record
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            conn.execute(
                """INSERT INTO v2_contract_documents
                   (contract_type, record_id, version, payload, payload_sha256,
                    rights_route_id, rights_version, valid_from)
                   VALUES ('EpisodePack', %s, 1, %s, %s, 'original-fiction', 1, now())""",
                (uuid.uuid4(), psycopg.types.json.Jsonb({"schema_version": "1.0"}), "0" * 64),
            )
    assert migrate(dsn) == []


def test_season_story_ledger_migration_preserves_existing_document(pg_server_dsn: str) -> None:
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0019")[-1] == "0019"
    existing = v2_episode_pack()
    existing_body = existing.model_dump(mode="json")
    existing_hash = canonical_hash(existing)
    with psycopg.connect(dsn) as conn:
        conn.execute(
            """INSERT INTO v2_contract_documents
               (contract_type, record_id, version, payload, payload_sha256,
                rights_route_id, rights_version, valid_from, current)
               VALUES ('EpisodePack', %s, %s, %s, %s, 'original-fiction', 1, %s, true)""",
            (
                existing.record_id,
                existing.version,
                psycopg.types.json.Jsonb(existing_body),
                existing_hash,
                existing.valid_from,
            ),
        )

    assert migrate(dsn) == [
        "0020",
        "0021",
        "0022",
        "0023",
        "0024",
        "0025",
        "0026",
        "0027",
        "0028",
        "0029",
        "0030",
        "0031",
        "0032",
        "0033",
        "0034",
        "0035",
        "0036",
        "0040",
        "0050",
        "0060",
        "0070",
        "0080",
        "0081",
        "0082",
        "0083",
    ]
    ledger = v2_season_story_ledger()
    ledger_body = ledger.model_dump(mode="json")
    ledger_hash = canonical_hash(ledger)
    with psycopg.connect(dsn) as conn:
        preserved = conn.execute(
            "SELECT payload, payload_sha256 FROM v2_contract_documents WHERE record_id = %s",
            (existing.record_id,),
        ).fetchone()
        assert preserved == (existing_body, existing_hash)
        conn.execute(
            """INSERT INTO v2_contract_documents
               (contract_type, record_id, version, payload, payload_sha256,
                rights_route_id, rights_version, valid_from, current)
               VALUES ('SeasonStoryLedger', %s, %s, %s, %s, 'original-fiction', 1, %s, true)""",
            (
                ledger.record_id,
                ledger.version,
                psycopg.types.json.Jsonb(ledger_body),
                ledger_hash,
                ledger.valid_from,
            ),
        )
        stored = conn.execute(
            "SELECT payload, payload_sha256 FROM v2_contract_documents WHERE record_id = %s",
            (ledger.record_id,),
        ).fetchone()
        readback = type(ledger).model_validate(stored[0])
        assert stored[1] == canonical_hash(readback) == ledger_hash
        assert readback == ledger
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            conn.execute(
                """INSERT INTO v2_contract_documents
                   (contract_type, record_id, version, payload, payload_sha256,
                    rights_route_id, rights_version, valid_from)
                   VALUES ('UnknownDocument', %s, 1, %s, %s, 'original-fiction', 1, now())""",
                (uuid.uuid4(), psycopg.types.json.Jsonb({"schema_version": "2.0"}), "0" * 64),
            )


def test_pre_0019_backup_restore_recovers_checkpoint(pg_server_dsn: str, tmp_path: Path) -> None:
    pg_dump = shutil.which("pg_dump")
    pg_restore = shutil.which("pg_restore")
    if pg_dump is None or pg_restore is None:
        pytest.skip("pg_dump and pg_restore are required for backup-restore acceptance")

    source_dsn = _fresh_db(pg_server_dsn)
    assert migrate(source_dsn, target="0018")[-1] == "0018"
    with Database(source_dsn) as db, db.transaction() as tx:
        season_id = seed_season(tx)
        episode_id = seed_episode(tx, season_id)

    backup = tmp_path / "pre-0019.dump"
    subprocess.run([pg_dump, "--format=custom", "--file", str(backup), source_dsn], check=True)
    assert backup.is_file() and backup.stat().st_size > 0

    assert migrate(source_dsn) == [
        "0019",
        "0020",
        "0021",
        "0022",
        "0023",
        "0024",
        "0025",
        "0026",
        "0027",
        "0028",
        "0029",
        "0030",
        "0031",
        "0032",
        "0033",
        "0034",
        "0035",
        "0036",
        "0040",
        "0050",
        "0060",
        "0070",
        "0080",
        "0081",
        "0082",
        "0083",
    ]
    restored_dsn = _fresh_db(pg_server_dsn)
    subprocess.run(
        [pg_restore, "--exit-on-error", "--dbname", restored_dsn, str(backup)], check=True
    )

    restored_tables = _tables(restored_dsn)
    assert "episodes" in restored_tables
    assert "v2_contract_documents" not in restored_tables
    with psycopg.connect(restored_dsn) as conn:
        assert conn.execute(
            "SELECT season_id FROM episodes WHERE id = %s", (episode_id,)
        ).fetchone() == (season_id,)
        assert conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
        ).fetchone() == ("0018",)


def test_restart_round_trip_keeps_rows_assets_and_hashes(tmp_path: Path) -> None:
    # The server data dir must be traversable by the postgres OS user, so it lives in
    # its own mkdtemp directory rather than pytest's root-only tmp_path.
    pg_root = Path(tempfile.mkdtemp(prefix="microdrama-pg-restart-"))
    server = EphemeralPostgres(root=pg_root, keep=True)
    dsn = server.start()
    try:
        migrate(dsn)
        store_root = tmp_path / "objects"
        store = FilesystemObjectStore(store_root)
        descriptor = asset_descriptor()
        stored = store.put_bytes(descriptor.object_key, b"fake media bytes", media_type="video/mp4")
        descriptor = descriptor.model_copy(
            update={"sha256": stored.sha256, "size_bytes": stored.size_bytes}
        )
        with Database(dsn) as db, db.transaction() as tx:
            season_id = seed_season(tx)
            episode_id = seed_episode(tx, season_id)
            descriptor = descriptor.model_copy(update={"episode_id": episode_id, "lineage": []})
            register_asset(tx, descriptor)
    finally:
        server.stop()  # keep=True: data directory survives

    restarted = EphemeralPostgres(root=pg_root, port=server.port, keep=False)
    dsn = restarted.start()
    try:
        assert migrate(dsn) == []
        new_store = FilesystemObjectStore(store_root)  # new process-equivalent instance
        with Database(dsn) as db, db.transaction() as tx:
            again = get_asset(tx, descriptor.asset_id)
        assert again == descriptor
        assert new_store.verify(again.object_key, again.sha256)
        assert new_store.get_bytes(again.object_key) == b"fake media bytes"
    finally:
        restarted.stop()


def test_changed_applied_migration_is_refused(pg_server_dsn: str, tmp_path: Path) -> None:
    copy = tmp_path / "migrations"
    shutil.copytree(MIGRATIONS_DIR, copy)
    dsn = _fresh_db(pg_server_dsn)
    migrate(dsn, directory=copy)
    target = copy / "0006_registries.sql"
    target.write_text(target.read_text() + "\n-- edited after apply\n")
    with pytest.raises(MigrationError):
        migrate(dsn, directory=copy)
    assert ("0006", "registries", "CHANGED") in status(dsn, directory=copy)


def test_concurrent_migrators_apply_each_version_once(pg_server_dsn: str) -> None:
    dsn = _fresh_db(pg_server_dsn)
    results: list[list[str]] = []
    errors: list[BaseException] = []

    def run() -> None:
        try:
            results.append(migrate(dsn))
        except BaseException as exc:  # pragma: no cover - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=run) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors
    applied = sorted(v for r in results for v in r)
    assert applied == [m.version for m in discover()]


def test_advisory_lock_times_out_with_a_typed_error(db, db_dsn) -> None:
    """DBR-3: ``advisory_lock`` bounds its wait and fails typed, never hangs.

    A second session holds the same key; the caller asks for a 0.5 s timeout.
    The old code blocked on ``pg_advisory_lock`` forever. Now ``SET
    lock_timeout`` bounds the wait and the failure is a ``ServiceUnavailable``
    naming the lock, raised well inside the bound."""
    from microdrama.contracts.errors import ServiceUnavailable

    key = 4_972_026_112  # distinct from FIRST_BOOT_SEED_LOCK_KEY and the migrator's key
    holder = psycopg.connect(db_dsn, autocommit=True)
    try:
        holder.execute("SELECT pg_advisory_lock(%s)", (key,))
        started = time.monotonic()
        with pytest.raises(ServiceUnavailable, match=f"advisory lock {key}"):
            with db.advisory_lock(key, timeout_s=0.5):
                pass
        waited = time.monotonic() - started
    finally:
        holder.close()
    assert 0.4 <= waited <= 5.0, f"the wait must be bounded by the timeout (waited {waited:.2f}s)"


def test_a_t16_populated_0027_upgrade_to_head(pg_server_dsn: str) -> None:
    """A-T16: 0028-0031 apply on a populated, accepted-0027 V1 database.

    Every existing row survives compared, applied 0001-0027 checksums are unchanged,
    workflow_version backfills to 'v1', the preserved V1 diagnostic contract holds
    after 0029 (original SQLSTATE/constraint/primary message under legacy failure
    precedence — N1R-11/N1R3-5), V3-only rules raise the new names, and the new
    identity/work-scope columns are NULL on every pre-existing row.
    """
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0027")[-1] == "0027"
    from microdrama.testing.seed import (
        seed_episode,
        seed_human_session,
        seed_job,
        seed_owner,
        seed_season,
    )

    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            session = seed_human_session(tx, owner)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            seed_job(tx, semantic_key="at16:v1")
        with db.transaction(readonly=True) as tx:
            seasons_before = tx.fetchall("SELECT * FROM seasons ORDER BY id")
            episodes_before = tx.fetchall("SELECT * FROM episodes ORDER BY id")
            jobs_before = tx.fetchall("SELECT * FROM jobs ORDER BY id")

        applied = migrate(dsn)
        assert applied == [
            "0028",
            "0029",
            "0030",
            "0031",
            "0032",
            "0033",
            "0034",
            "0035",
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            # every existing row compared and unchanged in its pre-existing columns
            seasons_after = tx.fetchall("SELECT * FROM seasons ORDER BY id")
            episodes_after = tx.fetchall("SELECT * FROM episodes ORDER BY id")
            jobs_after = tx.fetchall("SELECT * FROM jobs ORDER BY id")
            assert len(seasons_after) == len(seasons_before) == 1
            assert {k: v for k, v in dict(seasons_after[0]).items() if k != "workflow_version"} == {
                k: v for k, v in dict(seasons_before[0]).items() if k != "workflow_version"
            }
            assert seasons_after[0]["workflow_version"] == "v1"  # backfilled
            assert [dict(r) for r in episodes_after] == [dict(r) for r in episodes_before]
            for after, before in zip(jobs_after, jobs_before, strict=True):
                row = dict(after)
                # A1's new work-scope columns are NULL on every pre-existing row.
                assert row["track"] is None
                assert row["extension_id"] is None
                assert row["logical_work_id"] is None
                assert row["replaces_job_id"] is None
                assert row["defer_reason"] == before["defer_reason"]
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM approval_events WHERE activation_id IS NOT NULL "
                    "OR extension_id IS NOT NULL"
                )
                == 0
            )
            # The migrator itself proved the 0001-0027 file checksums unchanged by
            # applying on top of them (it refuses a changed applied file).
            assert all(state == "APPLIED" for _, _, state in status(dsn))

        # The preserved V1 diagnostic contract after 0029 (N1R-11/N1R3-5): a new gate
        # value on a season entity fails the ORIGINAL scope check, on an episode
        # entity the ORIGINAL gate-type check; the messages are PostgreSQL's template.
        def _v1_insert(gate: str, entity_type: str, entity_id) -> None:
            with db.transaction() as tx:
                try:
                    tx.execute(
                        "INSERT INTO approval_events (id, gate_type, action, entity_type, "
                        "entity_id, expected_revision, package_hash, actor_owner_id, "
                        "actor_session_id, idempotency_key, command_hash) "
                        "VALUES (%s, %s, 'REJECT', %s, %s, 0, %s, %s, %s, %s, %s)",
                        (
                            uuid.uuid4(),
                            gate,
                            entity_type,
                            entity_id,
                            "a" * 64,
                            owner,
                            session,
                            f"at16-{uuid.uuid4().hex[:8]}",
                            "a" * 64,
                        ),
                    )
                except psycopg.Error as exc:
                    raise translate_db_error(exc) from exc

        for entity_type, entity_id, constraint in (
            ("season", season_id, "approval_events_check"),
            ("episode", episode_id, "approval_events_gate_type_check"),
        ):
            with pytest.raises(Conflict) as excinfo:
                _v1_insert("STORY_LOCK", entity_type, entity_id)
            assert excinfo.value.details.get("constraint") == constraint
            assert excinfo.value.details.get("sqlstate") == "23514"
            assert excinfo.value.message == (
                f'new row for relation "approval_events" violates check constraint "{constraint}"'
            )

        # V1 rows keep the one-per-revision rule under its original index name.
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO approval_events (id, gate_type, action, entity_type, entity_id, "
                "expected_revision, package_hash, actor_owner_id, actor_session_id, "
                "idempotency_key, command_hash) "
                "VALUES (%s, 'SEASON_CONCEPT', 'REJECT', 'season', %s, 1, %s, %s, %s, %s, %s)",
                (
                    uuid.uuid4(),
                    season_id,
                    "a" * 64,
                    owner,
                    session,
                    f"at16-v1-{uuid.uuid4().hex[:8]}",
                    "a" * 64,
                ),
            )
        with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
            tx.execute(
                "INSERT INTO approval_events (id, gate_type, action, entity_type, entity_id, "
                "expected_revision, package_hash, actor_owner_id, actor_session_id, "
                "idempotency_key, command_hash) "
                "VALUES (%s, 'SEASON_CONCEPT', 'REJECT', 'season', %s, 1, %s, %s, %s, %s, %s)",
                (
                    uuid.uuid4(),
                    season_id,
                    "a" * 64,
                    owner,
                    session,
                    f"at16-v1-{uuid.uuid4().hex[:8]}",
                    "a" * 64,
                ),
            )
        assert excinfo.value.details.get("constraint") == "approval_events_one_per_revision"

    assert EXPECTED_TABLES <= _tables(dsn)


def _seed_v3_season(tx) -> uuid.UUID:
    """A minimal v3 season row (the A1 command's shape) for budget-schema tests."""
    from microdrama.contracts.examples import season_scope
    from microdrama.persistence.db import insert_row

    season_id = uuid.uuid4()
    insert_row(
        tx,
        "seasons",
        {
            "id": season_id,
            "state": "PROPOSED",
            "title_th": "v3",
            "title_en": "v3",
            "approved_scope_hash": canonical_hash(season_scope()),
            "workflow_version": "v3",
        },
    )
    return season_id


def test_a2_0032_upgrade_on_populated_v1(pg_server_dsn: str) -> None:
    """A-T16 (A2 part 1): 0032 applies on a populated V1 database at 0031 head.

    Every existing row survives compared, applied 0001-0031 checksums are unchanged
    (the migrator refuses changed applied files), the new parent column is NULL, and
    the replaced 0003:27-28 predicate refuses the same V1 overage with the trigger's
    message on INSERT and UPDATE (N2-2). The new kind/cap/parent rules hold:
    season-scope accounts are v3-only, V1 kinds keep the US$10 bound verbatim, the
    season kinds allow the US$1,000 sanity ceiling, each season has at most one
    SEASON_SETUP/SEASON account, and the parent relationship is a child of this
    season's SEASON account, set once.
    """
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0031")[-1] == "0031"
    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            account_id = uuid.uuid4()
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd)"
                " VALUES (%s, 'EPISODE', %s, %s, 10000000)",
                (account_id, season_id, episode_id),
            )
        with db.transaction(readonly=True) as tx:
            account_before = dict(
                tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (account_id,))
            )

        assert migrate(dsn) == [
            "0032",
            "0033",
            "0034",
            "0035",
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            account_after = dict(
                tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (account_id,))
            )
            assert all(account_after[k] == v for k, v in account_before.items())
            assert account_after["parent_account_id"] is None
            assert all(state == "APPLIED" for _, _, state in status(dsn))

        # The replaced 0003:27-28 predicate refuses the same V1 overage with the
        # trigger's message, on INSERT and on UPDATE (N2-2).
        with pytest.raises(Conflict) as insert_refusal:
            with db.transaction() as tx:
                tx.execute(
                    "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id,"
                    " cap_micro_usd, accrued_micro_usd)"
                    " VALUES (%s, 'EPISODE', %s, %s, 10000000, 10000001)",
                    (uuid.uuid4(), season_id, episode_id),
                )
        assert insert_refusal.value.details.get("sqlstate") == "23514"
        assert insert_refusal.value.message == (
            "committed spend exceeds the effective cap unless recorded as overrun"
        )
        with pytest.raises(Conflict) as update_refusal:
            with db.transaction() as tx:
                tx.execute(
                    "UPDATE budget_accounts SET settled_micro_usd = 10000001 WHERE id = %s",
                    (account_id,),
                )
        assert update_refusal.value.message == insert_refusal.value.message

        # Season-scope accounts are v3-only: a v1 season refuses SEASON_SETUP.
        with pytest.raises(Conflict, match="season-scope budget accounts"):
            with db.transaction() as tx:
                tx.execute(
                    "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd)"
                    " VALUES (%s, 'SEASON_SETUP', %s, 0)",
                    (uuid.uuid4(), season_id),
                )

        # Kind/cap matrix: V1 kinds keep the US$10 bound verbatim; the season kinds
        # allow the US$1,000 sanity ceiling and nothing above it.
        with db.transaction() as tx:
            v3_season = _seed_v3_season(tx)
            v3_episode = uuid.uuid4()
            tx.execute(
                "INSERT INTO episodes (id, season_id, episode_number, state, approved_scope_hash)"
                " VALUES (%s, %s, 9, 'PLANNED', %s)",
                (v3_episode, v3_season, "a" * 64),
            )

        def _insert_account(kind: str, cap: int) -> None:
            with db.transaction() as tx:
                tx.execute(
                    "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id,"
                    " cap_micro_usd) VALUES (%s, %s, %s, %s, %s)",
                    (uuid.uuid4(), kind, v3_season, v3_episode if kind == "EPISODE" else None, cap),
                )

        with pytest.raises(Conflict, match="cap out of range"):
            _insert_account("EPISODE", 10_000_001)  # the verbatim V1 bound
        _insert_account("SEASON_SETUP", 1_000_000_000)  # the sanity ceiling
        with pytest.raises(Conflict, match="cap out of range"):
            _insert_account("SEASON_SETUP", 1_000_000_001)
        _insert_account("SEASON", 1_000_000_000)

        # Unique partial indexes: one SEASON_SETUP and one SEASON per season.
        for kind in ("SEASON_SETUP", "SEASON"):
            with pytest.raises(DuplicateSemanticKey):
                _insert_account(kind, 0)

        # Parent rules: only a child of this season's SEASON account, set once.
        with db.transaction() as tx:
            season_account = tx.fetchval(
                "SELECT id FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON'",
                (v3_season,),
            )
            setup_account = tx.fetchval(
                "SELECT id FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON_SETUP'",
                (v3_season,),
            )
            tx.execute(
                "UPDATE budget_accounts SET parent_account_id = %s WHERE id = %s",
                (season_account, setup_account),
            )
        with pytest.raises(Conflict, match="only a child account"):
            with db.transaction() as tx:
                tx.execute(  # the SEASON aggregate may never take a parent (and a
                    # parentless row keeps the set-once trigger quiet, so the rules
                    # trigger is the one that answers)
                    "UPDATE budget_accounts SET parent_account_id = %s WHERE id = %s",
                    (season_account, season_account),
                )
        with db.transaction() as tx:  # create a second season's SEASON account
            other = _seed_v3_season(tx)
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd)"
                " VALUES (%s, 'SEASON', %s, 0)",
                (uuid.uuid4(), other),
            )
            other_season_account = tx.fetchval(
                "SELECT id FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON'",
                (other,),
            )
        with pytest.raises(Conflict, match="set once"):
            with db.transaction() as tx:  # re-pointing an attached child is refused
                tx.execute(
                    "UPDATE budget_accounts SET parent_account_id = %s WHERE id = %s",
                    (other_season_account, setup_account),
                )
        assert EXPECTED_TABLES <= _tables(dsn)


def _seed_v1_reservation(tx, account_id: uuid.UUID, *, semantic_key: str) -> uuid.UUID:
    """A minimal V1 reservation row (step_key NULL by construction)."""

    from microdrama.contracts.cost import ExposureCeilings
    from microdrama.contracts.enums import PriceUnit
    from microdrama.persistence.db import jsonb
    from microdrama.testing.fakes import fake_price_quote

    reservation_id = uuid.uuid4()
    price = fake_price_quote(unit=PriceUnit.GPU_SECOND)
    tx.execute(
        "INSERT INTO reservations (id, account_id, request_id, semantic_key, request_hash,"
        " category, queue, provider, operation_kind, price, ceilings, reserved_micro_usd,"
        " state, expires_at, season_id)"
        " VALUES (%s, %s, %s, %s, %s, 'GPU_GENERATION', 'production', 'runpod',"
        " 'render.frame', %s, %s, 1_000_000, 'ACTIVE', %s, %s)",
        (
            reservation_id,
            account_id,
            uuid.uuid4(),
            semantic_key,
            "b" * 64,
            jsonb(price),
            jsonb(ExposureCeilings(timeout_ms=60_000, max_units=10)),
            tx.fetchval("SELECT now() + interval '1 hour'"),
            tx.fetchval("SELECT season_id FROM budget_accounts WHERE id = %s", (account_id,)),
        ),
    )
    return reservation_id


def test_a2_0033_mutex_steps_and_step_attribution(pg_server_dsn: str) -> None:
    """A-T16 (A2 part 2): 0033 applies on a populated V1 database at 0032 head.

    V1 reservations/charges keep ``step_key`` NULL; ``season_budget_mutex`` is
    v3-only and append-only; ``budget_steps`` is guarded (step-key domain, base
    counters immutable identity, no delete); the reservation and charge step
    rules hold for v1 (no step ever) and v3 (a budgeted step of the account's
    kind); a reservation's step identity is immutable.
    """
    from microdrama.persistence.db import jsonb

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0032")[-1] == "0032"
    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            account_id = uuid.uuid4()
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd)"
                " VALUES (%s, 'EPISODE', %s, %s, 10000000)",
                (account_id, season_id, episode_id),
            )
            reservation_id = _seed_v1_reservation(tx, account_id, semantic_key="at16-v1-res")
            charge_id = uuid.uuid4()
            tx.execute(
                "INSERT INTO charges (id, account_id, reservation_id, receipt_id, provider,"
                " provider_receipt_id, kind, cost_basis, provenance, category, amount_micro_usd,"
                " units, unit, observed_at, receipt)"
                " VALUES (%s, %s, %s, %s, 'runpod', 'at16-v1-charge-1', 'ACCRUAL',"
                " 'PROVIDER_REPORTED', 'LIVE_PROVIDER', 'GPU_GENERATION', 1_000_000, 100,"
                " 'gpu.second', now(), %s)",
                (charge_id, account_id, reservation_id, uuid.uuid4(), jsonb({"kind": "ACCRUAL"})),
            )

        assert migrate(dsn) == [
            "0033",
            "0034",
            "0035",
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            assert (
                tx.fetchval("SELECT step_key FROM reservations WHERE id = %s", (reservation_id,))
                is None
            )
            assert tx.fetchval("SELECT step_key FROM charges WHERE id = %s", (charge_id,)) is None
            assert all(state == "APPLIED" for _, _, state in status(dsn))

        # v3-only: the season budget mutex exists only for v3 seasons.
        with pytest.raises(Conflict, match="v3 budget records"):
            with db.transaction() as tx:
                tx.execute("INSERT INTO season_budget_mutex (season_id) VALUES (%s)", (season_id,))

        with db.transaction() as tx:
            v3_season = _seed_v3_season(tx)
            tx.execute("INSERT INTO season_budget_mutex (season_id) VALUES (%s)", (v3_season,))
            setup_account = uuid.uuid4()
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd)"
                " VALUES (%s, 'SEASON_SETUP', %s, 0)",
                (setup_account, v3_season),
            )
            episode_account = uuid.uuid4()
            v3_episode = uuid.uuid4()
            tx.execute(
                "INSERT INTO episodes (id, season_id, episode_number, state, approved_scope_hash)"
                " VALUES (%s, %s, 1, 'PLANNED', %s)",
                (v3_episode, v3_season, "d" * 64),
            )
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd)"
                " VALUES (%s, 'EPISODE', %s, %s, 10000000)",
                (episode_account, v3_season, v3_episode),
            )
            tx.execute(
                "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd)"
                " VALUES (%s, 'step_01', 5_000_000)",
                (v3_season,),
            )
            tx.execute(
                "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd)"
                " VALUES (%s, 'step_05', 20_000_000)",
                (v3_season,),
            )
        with pytest.raises(Conflict):  # append-only mutex
            with db.transaction() as tx:
                tx.execute("UPDATE season_budget_mutex SET created_at = now()")
        with pytest.raises(Conflict):
            with db.transaction() as tx:
                tx.execute("DELETE FROM season_budget_mutex")

        # budget_steps: the step-key domain, identity immutability, no delete.
        with pytest.raises(Conflict):
            with db.transaction() as tx:
                tx.execute(
                    "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd)"
                    " VALUES (%s, 'step_11', 1)",
                    (v3_season,),
                )
        with pytest.raises(Conflict, match="immutable"):
            with db.transaction() as tx:
                tx.execute(
                    "UPDATE budget_steps SET step_key = 'launch' WHERE season_id = %s"
                    " AND step_key = 'step_01'",
                    (v3_season,),
                )
        with pytest.raises(Conflict):
            with db.transaction() as tx:
                tx.execute(
                    "DELETE FROM budget_steps WHERE season_id = %s AND step_key = 'step_01'",
                    (v3_season,),
                )

        # A v3 reservation on the setup account under its real step; refused
        # for an unbudgeted step, a production step on the setup account and a
        # NULL step; the step identity is then immutable.
        with db.transaction() as tx:
            v3_reservation = _seed_v3_reservation(tx, setup_account, step_key="step_01")
        with pytest.raises(Conflict, match="budgeted step"):
            with db.transaction() as tx:  # no such step row for the season
                _seed_v3_reservation(
                    tx, setup_account, step_key="launch", semantic_key="at16-no-step"
                )
        with pytest.raises(Conflict, match="budgeted step"):
            with db.transaction() as tx:  # a production step on a setup account
                _seed_v3_reservation(
                    tx, setup_account, step_key="step_05", semantic_key="at16-wrong-kind"
                )
        with pytest.raises(Conflict, match="budgeted step"):
            with db.transaction() as tx:  # NULL step on a v3 account
                _seed_v3_reservation(
                    tx, setup_account, step_key=None, semantic_key="at16-null-step"
                )
        with pytest.raises(Conflict, match="immutable"):
            with db.transaction() as tx:
                tx.execute(
                    "UPDATE reservations SET step_key = 'step_02' WHERE id = %s", (v3_reservation,)
                )
        with pytest.raises(Conflict, match="carry no step"):
            with db.transaction() as tx:  # a v1 reservation may never carry a step
                tx.execute(
                    "INSERT INTO reservations (id, account_id, request_id, semantic_key,"
                    " request_hash, category, queue, provider, operation_kind, price, ceilings,"
                    " reserved_micro_usd, state, expires_at, season_id, step_key)"
                    " VALUES (%s, %s, %s, 'at16-v1-with-step', %s, 'GPU_GENERATION',"
                    " 'production', 'runpod', 'render.frame',"
                    " (SELECT price FROM reservations WHERE id = %s),"
                    " (SELECT ceilings FROM reservations WHERE id = %s), 1_000_000,"
                    " 'ACTIVE', now() + interval '1 hour', %s, 'step_01')",
                    (
                        uuid.uuid4(),
                        account_id,
                        uuid.uuid4(),
                        "e" * 64,
                        reservation_id,
                        reservation_id,
                        season_id,
                    ),
                )

        # charges carry their reservation's step; a mismatch refuses.
        with pytest.raises(Conflict, match="carries its reservation"):
            with db.transaction() as tx:
                tx.execute(
                    "INSERT INTO charges (id, account_id, reservation_id, receipt_id, provider,"
                    " provider_receipt_id, kind, cost_basis, provenance, category,"
                    " amount_micro_usd, units, unit, observed_at, step_key, receipt)"
                    " VALUES (%s, %s, %s, %s, 'runpod', 'at16-v3-charge-1', 'ACCRUAL',"
                    " 'PROVIDER_REPORTED', 'LIVE_PROVIDER', 'RESEARCH_SCRIPT_PROMPTS_METADATA',"
                    " 1_000_000, 100, 'gpu.second', now(), 'step_02', %s)",
                    (
                        uuid.uuid4(),
                        setup_account,
                        v3_reservation,
                        uuid.uuid4(),
                        jsonb({"kind": "ACCRUAL"}),
                    ),
                )


def _seed_v3_reservation(tx, account_id: uuid.UUID, *, step_key, semantic_key: str = "at16-v3-res"):
    """A v3 reservation with an explicit step (NULL allowed for negatives)."""
    from microdrama.contracts.cost import ExposureCeilings
    from microdrama.contracts.enums import PriceUnit
    from microdrama.persistence.db import jsonb
    from microdrama.testing.fakes import fake_price_quote

    reservation_id = uuid.uuid4()
    tx.execute(
        "INSERT INTO reservations (id, account_id, request_id, semantic_key, request_hash,"
        " category, queue, provider, operation_kind, price, ceilings, reserved_micro_usd,"
        " state, expires_at, season_id, step_key)"
        " VALUES (%s, %s, %s, %s, %s, 'RESEARCH_SCRIPT_PROMPTS_METADATA', 'production',"
        " 'runpod', 'storage.write', %s, %s, 1_000_000, 'ACTIVE', %s, %s, %s)",
        (
            reservation_id,
            account_id,
            uuid.uuid4(),
            semantic_key,
            "c" * 64,
            jsonb(fake_price_quote(unit=PriceUnit.GPU_SECOND)),
            jsonb(ExposureCeilings(timeout_ms=60_000, max_units=10)),
            tx.fetchval("SELECT now() + interval '1 hour'"),
            tx.fetchval("SELECT season_id FROM budget_accounts WHERE id = %s", (account_id,)),
            step_key,
        ),
    )
    return reservation_id


def test_a2_0034_cap_amendments_and_runtime_role(pg_server_dsn: str, runtime_login: str) -> None:
    """A-T16 (A2 part 3): 0034 applies on a populated V1 database at 0033 head.

    Every V1 row survives, ``amendment_revision`` starts at 0, the three A2
    tables join ``EXPECTED_TABLES``, and the function-only write boundary is
    provisioned: ``md_runtime`` is a NOLOGIN group with exactly the runtime
    grants (SELECT on the amendment table, SELECT/UPDATE on the working tables,
    EXECUTE on the function — no INSERT anywhere), and a login whose only
    membership is ``md_runtime`` is refused a direct amendment INSERT.
    """
    import psycopg

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0033")[-1] == "0033"
    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            account_id = uuid.uuid4()
            tx.execute(
                "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd)"
                " VALUES (%s, 'EPISODE', %s, %s, 10000000)",
                (account_id, season_id, episode_id),
            )

        assert migrate(dsn) == [
            "0034",
            "0035",
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            assert all(state == "APPLIED" for _, _, state in status(dsn))
            assert (
                tx.fetchval(
                    "SELECT amendment_revision FROM budget_accounts WHERE id = %s", (account_id,)
                )
                == 0
            )
            assert tx.fetchval(
                "SELECT pg_has_role(%s, current_user, 'MEMBER')", ("md_runtime",)
            ) in (False, None)  # the superuser harness is not in the runtime role

    # md_runtime is a NOLOGIN group, never a member of the migration owner, with
    # exactly the runtime grants (N2R3-2).
    with psycopg.connect(dsn, autocommit=True) as conn:
        role = conn.execute(
            "SELECT rolcanlogin, rolsuper FROM pg_roles WHERE rolname = 'md_runtime'"
        ).fetchone()
        assert role is not None and role[0] is False and role[1] is False
        owner_name = conn.execute("SELECT current_user").fetchone()[0]
        assert (
            conn.execute(
                "SELECT pg_has_role('md_runtime', %s, 'MEMBER')", (owner_name,)
            ).fetchone()[0]
            is False
        )
        grants = {
            row[0]
            for row in conn.execute(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = 'md_runtime' AND table_name = 'account_cap_amendments'"
            ).fetchall()
        }
        assert grants == {"SELECT"}  # INSERT/UPDATE/DELETE unreachable via membership

    # The boundary holds for the role the application actually runs as: a login
    # whose only membership is md_runtime cannot INSERT the amendment table,
    # reads the working tables, and holds EXECUTE on the function.
    from psycopg.conninfo import make_conninfo

    login_dsn = make_conninfo(dsn, user=runtime_login)
    with psycopg.connect(login_dsn) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("INSERT INTO account_cap_amendments (id) VALUES (gen_random_uuid())")
        conn.rollback()  # the refused INSERT aborted the transaction, not the boundary
        assert conn.execute("SELECT count(*) FROM budget_accounts").fetchone()[0] >= 1
        assert (
            conn.execute(
                "SELECT has_function_privilege(current_user, 'md_apply_cap_amendment"
                "(uuid,uuid,bigint,bigint,jsonb,jsonb,uuid,uuid,text,text,uuid)', 'EXECUTE')"
            ).fetchone()[0]
            is True
        )


def test_lo_c6_md_apply_cap_amendment_body_matches_registry(db) -> None:
    """LO-C6 (A2R-13): the tracer's declaration for md_apply_cap_amendment is
    the COMPLETE locking sequence the function body actually takes — every FOR
    UPDATE statement, in order, parsed from pg_get_functiondef, with the
    multi-row ORDER BY requirement of LOCK-ORDER v1.3 rank 7b. An extra lock
    statement, a missing one, or a lost ORDER BY breaks the comparison; no
    marker-position shortcut remains."""
    import re

    import lock_tracer as lt

    with db.transaction(readonly=True) as tx:
        body = tx.fetchval(
            "SELECT pg_get_functiondef('md_apply_cap_amendment"
            "(uuid,uuid,bigint,bigint,jsonb,jsonb,uuid,uuid,text,text,uuid)'::regprocedure)"
        )
    assert body is not None
    # every statement carrying a locking clause, in body order
    statements = [part.strip() for part in body.split(";")]
    parsed = []
    for statement in statements:
        if not re.search(r"FOR\s+UPDATE", statement, re.IGNORECASE):
            continue
        table_match = re.search(
            r"FROM\s+((?:public\.)?[a-zA-Z_][a-zA-Z0-9_]*)", statement, re.IGNORECASE
        )
        assert table_match is not None, statement[:120]
        table = table_match.group(1).rsplit(".", 1)[-1]
        ordered = re.search(r"ORDER\s+BY", statement, re.IGNORECASE) is not None
        parsed.append((table, ordered))
    declared = [
        (entry["table"], bool(entry["multi_row"]))
        for entry in lt.SQL_FUNCTION_DECLARATIONS["md_apply_cap_amendment"]
    ]
    # the optional parent/tip/step entries materialize as statements only when
    # their guard admits; the ORDER-REQUIRED flag applies to those very rows
    assert [table for table, _ in parsed] == [table for table, _ in declared], list(
        zip(parsed, declared, strict=True)
    )
    for (table, ordered), (_, order_required) in zip(parsed, declared, strict=True):
        if order_required:
            assert ordered, f"{table}: v1.3 rank 7b requires the multi-row lock's ORDER BY"


# --- A3 (0035): the fence-input CHECK and stale_artifacts (A-T16 A3 part) --------------------------


def _v3_job_values(season_id: uuid.UUID, key: str, fence_input: object) -> tuple:
    """Column values for a direct-SQL track-bearing job row; ``fence_input`` is
    inserted verbatim as the ``expected_content_revision`` JSON value (a sentinel
    MISSING drops the key entirely). Fractional/exponent probes bypass the house
    ``jsonb()`` float guard with psycopg's raw adapter: the DB CHECK, not the
    Python convention, is what these rows must be refused by."""
    if fence_input is _MISSING:
        payload: dict = {"season_id": str(season_id)}
    else:
        payload = {"season_id": str(season_id), "expected_content_revision": fence_input}
    stored = psycopg.types.json.Jsonb(payload) if isinstance(fence_input, float) else jsonb(payload)
    return (
        uuid.uuid4(),
        "v3.test.step",
        1,
        "production",
        f"at16a3:{key}:{uuid.uuid4().hex[:8]}",
        "a" * 64,
        stored,
        season_id,
        "planning",
        "at16a3-" + key,
    )


_MISSING = object()


class _RawJson:
    """A pre-serialised JSON text (sent verbatim), for spellings like ``1e2`` the
    Python float path cannot express."""

    def __init__(self, text: str) -> None:
        self.text = text


def _insert_v3_job(conn, season_id: uuid.UUID, key: str, fence_input: object) -> None:
    values = list(_v3_job_values(season_id, key, fence_input))
    if isinstance(fence_input, _RawJson):
        values[6] = psycopg.types.json.Jsonb(fence_input.text, dumps=lambda t: t)
    conn.execute(
        "INSERT INTO jobs (id, job_type, job_version, queue, semantic_key, input_hash, "
        "input, status, season_id, track, logical_work_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'QUEUED', %s, %s, %s)",
        tuple(values),
    )


def test_a3_0035_fence_input_and_stale_artifacts_upgrade(pg_server_dsn: str) -> None:
    """A-T16 (A3 part): 0035 applies on a populated V1 database at the 0034 head.

    Every existing row survives compared, applied 0001-0034 checksums are unchanged
    (the migrator refuses changed applied files, so applying proves them), the fence
    CHECK is satisfied on every V1 row (track IS NULL), ``stale_artifacts`` lands in
    EXPECTED_TABLES with its catalog guards (TRUNCATE, integer numbers, append-only),
    and the N3-1 direct-SQL rejection matrix holds: track-bearing rows are refused for
    missing, JSON null, string (including digit strings), boolean, fractional, negative
    and overflowing (> int4) ``expected_content_revision`` values, while every
    integer-valued JSON spelling is admitted (jsonb normalises ``1e2`` to ``100``).
    """
    from microdrama.testing.seed import seed_episode, seed_job, seed_owner, seed_season

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0034")[-1] == "0034"
    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            seed_job(tx, semantic_key="at16a3:v1")
        with db.transaction(readonly=True) as tx:
            jobs_before = [dict(r) for r in tx.fetchall("SELECT * FROM jobs ORDER BY id")]

        assert migrate(dsn) == [
            "0035",
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            jobs_after = [dict(r) for r in tx.fetchall("SELECT * FROM jobs ORDER BY id")]
            assert jobs_after == jobs_before  # the fence CHECK passes trivially (track IS NULL)
            assert all(state == "APPLIED" for _, _, state in status(dsn))

        with psycopg.connect(dsn) as conn:
            # --- N3-1: every malformed shape is refused on INSERT -------------------------
            for key, bad in (
                ("missing", _MISSING),
                ("json_null", None),
                ("string", "7"),
                ("digit_string", "007"),
                ("boolean", True),
                ("fractional", 1.5),
                ("negative", -1),
                ("overflow", 2147483648),
            ):
                with pytest.raises(psycopg.errors.CheckViolation):
                    with conn.transaction():
                        _insert_v3_job(conn, season_id, key, bad)
            # integer-valued numbers in any JSON spelling are admitted (jsonb
            # normalises the exponent form to the integer 100 before any guard)
            exponent_form = _RawJson(
                '{"season_id": "' + str(season_id) + '", "expected_content_revision": 1e2}'
            )
            for key, good in (("plain", 3), ("exponent", exponent_form), ("zero", 0)):
                with conn.transaction():
                    _insert_v3_job(conn, season_id, key, good)
            # a V1 row (track NULL) is untouched by the CHECK whatever its input
            with conn.transaction():
                conn.execute(
                    "INSERT INTO jobs (id, job_type, job_version, queue, semantic_key, "
                    "input_hash, input, status) VALUES (%s, 'v1.thing', 1, 'production', "
                    "%s, %s, %s, 'QUEUED')",
                    (
                        uuid.uuid4(),
                        "at16a3:v1-free",
                        "b" * 64,
                        jsonb({"anything": "no fence required"}),
                    ),
                )
            # UPDATE of the immutable input is refused (identity trigger)
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        "UPDATE jobs SET input = input || '{\"expected_content_revision\": 99}' "
                        "WHERE track = 'planning' AND semantic_key LIKE 'at16a3:plain:%'"
                    )

            # --- stale_artifacts: N3-4 CHECK semantics + guards ---------------------------
            tracked_jobs = [
                row[0]
                for row in conn.execute(
                    "SELECT id FROM jobs WHERE track = 'planning' ORDER BY created_at, id"
                ).fetchall()
            ]
            assert len(tracked_jobs) >= 3
            job_id, other_job_id = tracked_jobs[0], tracked_jobs[1]

            def insert_stale(job: uuid.UUID, actual: int, reason: str, row_id: uuid.UUID) -> None:
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO stale_artifacts (id, job_id, season_id, episode_id, track, "
                        "expected_content_revision, actual_content_revision, reason) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (row_id, job, season_id, episode_id, "planning", 4, actual, reason),
                    )

            with pytest.raises(psycopg.errors.CheckViolation):
                insert_stale(job_id, 3, "stale_content_revision", uuid.uuid4())  # actual < expected
            with pytest.raises(psycopg.errors.CheckViolation):
                insert_stale(job_id, 4, "stale_content_revision", uuid.uuid4())  # equal + stale
            insert_stale(job_id, 4, "cancelled_operation_result", uuid.uuid4())  # N3-4's equal case
            insert_stale(other_job_id, 9, "stale_content_revision", uuid.uuid4())  # strict proof
            with pytest.raises(psycopg.errors.CheckViolation):
                insert_stale(job_id, 9, "no-such-reason", uuid.uuid4())  # reason vocabulary

            # append-only: UPDATE and DELETE refused
            evidence = conn.execute("SELECT id FROM stale_artifacts LIMIT 1").fetchone()[0]
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        "UPDATE stale_artifacts SET reason = 'stale_content_revision' "
                        "WHERE id = %s",
                        (evidence,),
                    )
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute("DELETE FROM stale_artifacts WHERE id = %s", (evidence,))
            # statement TRUNCATE refused
            with pytest.raises(psycopg.Error), conn.transaction():
                conn.execute("TRUNCATE stale_artifacts")
            # integer-numbers guard: a fractional number inside the jsonb evidence
            # (raw adapter — the house jsonb() helper refuses floats at the door,
            # the DB trigger is the backstop being probed here)
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO stale_artifacts (id, job_id, season_id, track, "
                        "expected_content_revision, actual_content_revision, reason, "
                        "artifact_refs) VALUES (%s, %s, %s, %s, 1, 2, "
                        "'stale_content_revision', %s)",
                        (
                            uuid.uuid4(),
                            job_id,
                            season_id,
                            "planning",
                            psycopg.types.json.Jsonb([{"kind": "image", "id": "x", "sha256": 1.5}]),
                        ),
                    )
            # one evidence row per (job, operation): a replay must not duplicate
            with pytest.raises(psycopg.errors.UniqueViolation):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO stale_artifacts (id, job_id, season_id, track, "
                        "expected_content_revision, actual_content_revision, reason) "
                        "VALUES (%s, %s, %s, %s, 4, 4, 'cancelled_operation_result')",
                        (uuid.uuid4(), job_id, season_id, "planning"),
                    )

    assert EXPECTED_TABLES <= _tables(dsn)


# --- A4 (0036): amendments + approval_supersessions (A-T16 A4 part) --------------------------------


def _a4_v3_season(conn, key: str) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A V3 season + track + owner + live session + season_owners link (raw SQL).

    Returns (season_id, owner_id, session_id). The session is live at insert time
    (expires an hour out), which is what md_amendment_requires_human_session judges.
    """
    season_id, owner_id, session_id, track_id = (
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
    )
    conn.execute(
        "INSERT INTO owners (id, username, password_hash) VALUES (%s, %s, %s)",
        (owner_id, f"a4-{key}-{owner_id.hex[:6]}", "x" * 60),
    )
    conn.execute(
        "INSERT INTO human_sessions (id, owner_id, token_hash, csrf_token_hash, expires_at) "
        "VALUES (%s, %s, %s, %s, now() + interval '1 hour')",
        (session_id, owner_id, f"a4tok-{session_id.hex}", f"a4csrf-{session_id.hex}"),
    )
    conn.execute(
        "INSERT INTO seasons (id, state, title_th, title_en, approved_scope_hash, workflow_version) "
        "VALUES (%s, 'PROPOSED', 'a4', 'a4', %s, 'v3')",
        (season_id, "a" * 64),
    )
    conn.execute(
        "INSERT INTO season_owners (season_id, owner_id, source) VALUES (%s, %s, 'CREATOR_AT_CREATION')",
        (season_id, owner_id),
    )
    conn.execute(
        "INSERT INTO season_tracks (id, season_id, planning_state, release_state) "
        "VALUES (%s, %s, 'PLANNED', 'NOT_SCHEDULED')",
        (track_id, season_id),
    )
    return season_id, owner_id, session_id


def _a4_v3_approval(
    conn, season_id: uuid.UUID, owner_id: uuid.UUID, session_id: uuid.UUID
) -> uuid.UUID:
    """A decided STORY_LOCK APPROVE for the V3 season (activation + approval rows).

    The 0030 identity trigger validates the pair at commit: the approval's
    activation_id, gate, scope and expected_revision must match the activation.
    """
    activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
    conn.execute(
        "INSERT INTO gate_activations (id, gate_type, season_id, binding_sha256, "
        "content_revision, decision_revision) VALUES (%s, 'STORY_LOCK', %s, %s, 0, 0)",
        (activation_id, season_id, "b" * 64),
    )
    conn.execute(
        "INSERT INTO approval_events (id, gate_type, action, entity_type, entity_id, "
        "expected_revision, package_hash, actor_owner_id, actor_session_id, idempotency_key, "
        "command_hash, feedback, activation_id) "
        "VALUES (%s, 'STORY_LOCK', 'APPROVE', 'season', %s, 0, %s, %s, %s, %s, %s, '[]'::jsonb, %s)",
        (
            approval_id,
            season_id,
            "b" * 64,
            owner_id,
            session_id,
            f"a4-{approval_id.hex[:8]}",
            "c" * 64,
            activation_id,
        ),
    )
    conn.execute(
        "INSERT INTO gate_activation_events (id, activation_id, kind, approval_event_id) "
        "VALUES (%s, %s, 'DECIDED', %s)",
        (uuid.uuid4(), activation_id, approval_id),
    )
    return approval_id


def _a4_amendment_values(
    season_id: uuid.UUID, owner_id: uuid.UUID, session_id: uuid.UUID, key: str
) -> tuple:
    return (
        uuid.uuid4(),
        season_id,
        "OPERATOR",
        f"a4-ref-{key}",
        "a4 test amendment",
        jsonb([{"kind": "character", "id": str(uuid.uuid4())}]),
        jsonb({"invalidated": [], "affected_scopes": [], "superseded_approvals": []}),
        jsonb({"units": {}, "estimated_micro_usd": 0}),
        "d" * 64,
        0,
        0,
        owner_id,
        session_id,
    )


_A4_AMENDMENT_INSERT = (
    "INSERT INTO amendments (id, season_id, trigger_kind, trigger_ref, reason, changed_roots, "
    "closure, cost_estimate, impact_sha256, scope_revision, scope_content_revision, "
    "confirmed_by_owner_id, confirmed_session_id) VALUES "
    "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)


def test_a4_0036_amendments_and_supersessions_upgrade(pg_server_dsn: str) -> None:
    """A-T16 (A4 part): 0036 applies on a populated V1 database at the 0035 head.

    Every existing row survives compared, applied 0001-0035 checksums are unchanged
    (the migrator refuses changed applied files, so applying proves them), both A4
    tables land with the catalog guards (append-only, TRUNCATE, integer numbers),
    and the guard matrix holds: an amendments row requires the season at workflow
    v3 with a live owner session bound by season_owners and integer jsonb numbers;
    a supersession requires its approval to be a V3 decision inside the amendment's
    season (a V1 approval can NEVER be superseded, by any writer); both tables are
    append-only; one supersession per approval, ever.
    """
    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0035")[-1] == "0035"
    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
        with db.transaction(readonly=True) as tx:
            before = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in ("seasons", "episodes", "approval_events", "jobs")
            }

        assert migrate(dsn) == [
            "0036",
            "0040",
            "0050",
            "0060",
            "0070",
            "0080",
            "0081",
            "0082",
            "0083",
        ]

        with db.transaction(readonly=True) as tx:
            after = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in ("seasons", "episodes", "approval_events", "jobs")
            }
            assert after == before
            assert all(state == "APPLIED" for _, _, state in status(dsn))
            assert tx.fetchval("SELECT count(*) FROM amendments") == 0
            assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 0

        # the V1 Gate-1 approval seed_season already recorded (SEASON_APPROVED)
        with Database(dsn) as sdb, sdb.transaction(readonly=True) as stx:
            v1_approval = stx.fetchval(
                "SELECT approval_event_id FROM seasons WHERE id = %s", (season_id,)
            )
        assert v1_approval is not None

        with psycopg.connect(dsn) as conn:
            # a valid V3 season + decided approval for the positive arms
            v3_season, v3_owner, v3_session = _a4_v3_season(conn, "pos")
            v3_approval = _a4_v3_approval(conn, v3_season, v3_owner, v3_session)
            other_season, other_owner, other_session = _a4_v3_season(conn, "other")
            other_approval = _a4_v3_approval(conn, other_season, other_owner, other_session)

            # --- amendments guards --------------------------------------------------------
            # v1 season refused (a session row exists but the season is not v3)
            v1_session = uuid.uuid4()
            conn.execute(
                "INSERT INTO human_sessions (id, owner_id, token_hash, csrf_token_hash, expires_at) "
                "VALUES (%s, %s, %s, %s, now() + interval '1 hour')",
                (v1_session, owner, f"a4tok-{v1_session.hex}", f"a4csrf-{v1_session.hex}"),
            )
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        _A4_AMENDMENT_INSERT,
                        _a4_amendment_values(season_id, owner, v1_session, "v1season"),
                    )
            # no live session: an unknown session id is refused
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        _A4_AMENDMENT_INSERT,
                        _a4_amendment_values(v3_season, v3_owner, uuid.uuid4(), "deadsession"),
                    )
            # owner not bound to the season (a second V3 season's owner)
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        _A4_AMENDMENT_INSERT,
                        _a4_amendment_values(v3_season, other_owner, other_session, "foreignowner"),
                    )
            # fractional numbers inside the jsonb cost estimate refused (raw adapter)
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    base = list(_a4_amendment_values(v3_season, v3_owner, v3_session, "float"))
                    base[7] = psycopg.types.json.Jsonb({"units": {}, "estimated_micro_usd": 1.5})
                    conn.execute(_A4_AMENDMENT_INSERT, tuple(base))
            # empty changed_roots refused
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    base = list(_a4_amendment_values(v3_season, v3_owner, v3_session, "noroots"))
                    base[5] = jsonb([])
                    conn.execute(_A4_AMENDMENT_INSERT, tuple(base))

            # the legal amendment row lands
            amendment_id = uuid.uuid4()
            with conn.transaction():
                conn.execute(
                    _A4_AMENDMENT_INSERT,
                    (
                        amendment_id,
                        *(_a4_amendment_values(v3_season, v3_owner, v3_session, "ok")[1:]),
                    ),
                )

            # --- supersession guards ------------------------------------------------------
            # a V1 approval (activation_id IS NULL) can never be superseded
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO approval_supersessions (id, approval_event_id, amendment_id) "
                        "VALUES (%s, %s, %s)",
                        (uuid.uuid4(), v1_approval, amendment_id),
                    )
            # an approval of a DIFFERENT season is outside the amendment's scope
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO approval_supersessions (id, approval_event_id, amendment_id) "
                        "VALUES (%s, %s, %s)",
                        (uuid.uuid4(), other_approval, amendment_id),
                    )
            # the in-scope V3 approval supersedes once
            with conn.transaction():
                conn.execute(
                    "INSERT INTO approval_supersessions (id, approval_event_id, amendment_id) "
                    "VALUES (%s, %s, %s)",
                    (uuid.uuid4(), v3_approval, amendment_id),
                )
            with pytest.raises(psycopg.errors.UniqueViolation):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO approval_supersessions (id, approval_event_id, amendment_id) "
                        "VALUES (%s, %s, %s)",
                        (uuid.uuid4(), v3_approval, amendment_id),
                    )

            # --- append-only + TRUNCATE guards --------------------------------------------
            for table, mutate in (
                ("amendments", "UPDATE amendments SET reason = 'no'"),
                ("approval_supersessions", "UPDATE approval_supersessions SET amendment_id = %s"),
            ):
                with pytest.raises(psycopg.Error):
                    with conn.transaction():
                        conn.execute(mutate, (amendment_id,) if "%s" in mutate else ())
                with pytest.raises(psycopg.Error):
                    with conn.transaction():
                        conn.execute(f"DELETE FROM {table}")  # noqa: S608
                with pytest.raises(psycopg.Error):
                    with conn.transaction():
                        conn.execute(f"TRUNCATE {table}")  # noqa: S608

    assert EXPECTED_TABLES <= _tables(dsn)


def test_a6a_0040_notifications_upgrade(pg_server_dsn: str) -> None:
    """A-T16 (A6a part): 0040 applies on a populated database at the 0036 head.

    Every existing row survives compared; both notification tables land with the
    catalog guards (immutable identity columns, TRUNCATE refusal, integer numbers);
    an intent is unique per (event_id, channel); an attempt's outcome is final once
    written; a terminal intent (DELIVERED / DEAD_LETTER) is never updated again; a
    possible_duplicate attempt is provable from history (an earlier AMBIGUOUS
    attempt of the same intent) and — C2/#475 — no longer capped at one per intent:
    after an ambiguity every later attempt stays flagged until a definitive outcome.
    """
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0036")[-1] == "0036"
    with Database(dsn) as db:
        with db.transaction() as tx:
            from microdrama.core.events import append_event

            event = append_event(
                tx,
                aggregate_type="season",
                aggregate_id=uuid.uuid4(),
                event_type="gate.waiting",
                payload={"gate": "STORY_LOCK"},
                correlation_id=uuid.uuid4(),
                occurred_at=datetime.now(tz=UTC),
            )
        with db.transaction(readonly=True) as tx:
            before = [dict(r) for r in tx.fetchall("SELECT * FROM domain_events ORDER BY 1")]

        assert migrate(dsn) == ["0040", "0050", "0060", "0070", "0080", "0081", "0082", "0083"]

        with db.transaction(readonly=True) as tx:
            after = [dict(r) for r in tx.fetchall("SELECT * FROM domain_events ORDER BY 1")]
            assert after == before
            assert tx.fetchval("SELECT count(*) FROM notification_intents") == 0
            assert tx.fetchval("SELECT count(*) FROM notification_attempts") == 0

    with psycopg.connect(dsn, autocommit=True) as conn:
        intent_id = uuid.uuid4()
        conn.execute(
            """INSERT INTO notification_intents (id, event_id, channel, state)
               VALUES (%s, %s, 'telegram', 'PENDING')""",
            (intent_id, event.event_id),
        )
        # unique per (event_id, channel) — a second telegram intent for the same event
        with pytest.raises(psycopg.errors.UniqueViolation):
            conn.execute(
                """INSERT INTO notification_intents (id, event_id, channel, state)
                   VALUES (%s, %s, 'telegram', 'PENDING')""",
                (uuid.uuid4(), event.event_id),
            )

        def _attempt(no: int, state: str = "CLAIMED", duplicate: bool = False) -> None:
            resolved = state != "CLAIMED"
            conn.execute(
                """INSERT INTO notification_attempts
                   (id, intent_id, attempt_no, state, possible_duplicate, outcome_at)
                   VALUES (%s, %s, %s, %s, %s, """
                + ("now()" if resolved else "NULL")
                + ")",
                (uuid.uuid4(), intent_id, no, state, duplicate),
            )

        # the flag requires an earlier AMBIGUOUS attempt of the same intent
        with pytest.raises(psycopg.errors.CheckViolation):
            _attempt(1, duplicate=True)
        _attempt(1, state="AMBIGUOUS")
        _attempt(2, duplicate=True)  # the flagged retry
        # C2 (#475): after an ambiguity every later attempt stays flagged until a
        # definitive outcome — the one-per-intent unique cap is gone; only the
        # provability trigger (an earlier AMBIGUOUS attempt) remains
        _attempt(3, duplicate=True)

        # an outcome is final: resolve attempt 2, then try to touch it
        conn.execute(
            """UPDATE notification_attempts SET state='DELIVERED', provider_message_id=7,
                   sent_at=now(), outcome_at=now()
               WHERE intent_id=%s AND attempt_no=2""",
            (intent_id,),
        )
        with pytest.raises(psycopg.Error):
            conn.execute(
                "UPDATE notification_attempts SET error_detail='x' "
                "WHERE intent_id=%s AND attempt_no=2",
                (intent_id,),
            )
        # identity columns are immutable on both tables
        with pytest.raises(psycopg.Error):
            conn.execute(
                "UPDATE notification_attempts SET attempt_no=9 WHERE intent_id=%s", (intent_id,)
            )
        with pytest.raises(psycopg.Error):
            conn.execute(
                "UPDATE notification_intents SET channel='email' WHERE id=%s", (intent_id,)
            )
        # a terminal intent is never updated again
        conn.execute(
            "UPDATE notification_intents SET state='DELIVERED', delivered_at=now() WHERE id=%s",
            (intent_id,),
        )
        with pytest.raises(psycopg.Error):
            conn.execute(
                "UPDATE notification_intents SET state='PENDING' WHERE id=%s", (intent_id,)
            )
        # the integer-numbers guard is attached to both tables (a runtime float probe
        # cannot fire here: every numeric column is a SQL integer, so a fractional
        # parameter is rounded by the assignment cast before any trigger sees it —
        # the guard matters for jsonb columns, of which these tables have none)
        triggers = {
            row[0]
            for row in conn.execute(
                "SELECT tgname FROM pg_trigger WHERE tgrelid IN ("
                " 'notification_intents'::regclass, 'notification_attempts'::regclass)"
                " AND NOT tgisinternal"
            ).fetchall()
        }
        for table in ("notification_intents", "notification_attempts"):
            assert f"{table}_integer_numbers" in triggers
            assert f"{table}_no_delete" in triggers
            assert f"{table}_no_truncate" in triggers
            with pytest.raises(psycopg.Error):  # both tables hold rows: the guard fires
                conn.execute(f"DELETE FROM {table}")  # noqa: S608
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(f"TRUNCATE {table}")  # noqa: S608

    assert EXPECTED_TABLES <= _tables(dsn)


# --- A6b (0050): the durable scheduler period tables (A-T16 A6b part; note §1-§2) ------------------


def test_a6b_0050_scheduler_tables_upgrade(pg_server_dsn: str) -> None:
    """A-T16 (A6b part): 0050 applies on a populated phase-A-head (0036) database.

    Every existing row survives compared, applied 0001-0036 checksums are unchanged
    (the migrator refuses changed applied files, so applying proves them), the three
    scheduler tables land empty with the full guard set (identity-immutable,
    append-only, TRUNCATE, integer numbers), and the CHECK matrix holds: the raw
    period token takes both shapes (a bucket integer and a local date), the
    `'CUTOVER'` effect_mode and the RETRYABLE/TERMINAL failure_kind vocabularies are
    enforced, and the partial PENDING index exists.
    """
    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0036")[-1] == "0036"
    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
        with db.transaction(readonly=True) as tx:
            before = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in ("seasons", "episodes", "approval_events", "jobs")
            }

    assert migrate(dsn) == ["0040", "0050", "0060", "0070", "0080", "0081", "0082", "0083"]

    with Database(dsn) as db:
        with db.transaction(readonly=True) as tx:
            after = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in ("seasons", "episodes", "approval_events", "jobs")
            }
            assert after == before
            for table in ("scheduler_ticks", "scheduler_firings", "scheduler_effect_intents"):
                assert tx.fetchval(f"SELECT count(*) FROM {table}") == 0  # noqa: S608
        assert all(state == "APPLIED" for _, _, state in status(dsn))
        assert EXPECTED_TABLES <= _tables(dsn)

    tick = uuid.uuid4()
    with psycopg.connect(dsn) as conn:
        # a legal tick row (the mutable columns status/finished_at/fired/errors/report
        # exist for the tick close; identity columns come next)
        conn.execute(
            "INSERT INTO scheduler_ticks (id, started_at, host, pid, status) "
            "VALUES (%s, now(), 'host-1', 4242, 'SUCCEEDED')",
            (tick,),
        )
        # the CUTOVER provenance row: interval bucket token + verbatim fired_at
        conn.execute(
            "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
            "period_start, fired_at, tick_id, effect_mode) VALUES "
            "(%s, 'w03-episode-cadence', 'interval', '12345', now(), now(), %s, 'CUTOVER')",
            (uuid.uuid4(), tick),
        )
        # the calendar token is a local date
        conn.execute(
            "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
            "period_start, fired_at, tick_id, effect_mode) VALUES "
            "(%s, 'v3-daily-summary', 'calendar', '2026-11-18', now(), now(), %s, 'ATOMIC')",
            (uuid.uuid4(), tick),
        )
        # a FAILED/RETRYABLE intent (the recovery pass's input)
        conn.execute(
            "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
            "state, failure_kind, started_at, tick_id) VALUES "
            "(%s, 'w12-gpu-janitor', '12346', 'gpu_janitor_sweep', 'FAILED', 'RETRYABLE', "
            "now(), %s)",
            (uuid.uuid4(), tick),
        )

        # --- CHECK vocabularies --------------------------------------------------------
        for kind in ("hourly", "weekly"):
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                        "period_start, fired_at, tick_id, effect_mode) VALUES "
                        "(%s, 'x-checks', %s, '1', now(), now(), %s, 'ATOMIC')",
                        (uuid.uuid4(), kind, tick),
                    )
        for n, mode in enumerate(("ATOMIC", "INTENTS", "CUTOVER"), start=101):
            conn.execute(
                "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                "period_start, fired_at, tick_id, effect_mode) VALUES "
                "(%s, 'x-modes', 'interval', %s, now(), now(), %s, %s)",
                (uuid.uuid4(), str(n), tick, mode),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                    "period_start, fired_at, tick_id, effect_mode) VALUES "
                    "(%s, 'x-modes', 'interval', '999', now(), now(), %s, 'BEST_EFFORT')",
                    (uuid.uuid4(), tick),
                )
        # the raw period token grammar: the CHECK is a shape check (a real date or an
        # integer), not calendar validation — the Python writer derives real dates
        for bad_key in ("sched:w03:123", "x1", "", "2026-11-18T09", "1a2b"):
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                        "period_start, fired_at, tick_id, effect_mode) VALUES "
                        "(%s, 'x-keys', 'interval', %s, now(), now(), %s, 'ATOMIC')",
                        (uuid.uuid4(), bad_key, tick),
                    )
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
                    "state, started_at, tick_id) VALUES "
                    "(%s, 'x-states', '1', 'x_effect', 'PENDINGLY', now(), %s)",
                    (uuid.uuid4(), tick),
                )
        # failure_kind is only vocabulary-checked when present, and only those two kinds
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
                    "state, failure_kind, started_at, tick_id) VALUES "
                    "(%s, 'x-kinds', '1', 'x_effect', 'FAILED', 'SOMETIMES', now(), %s)",
                    (uuid.uuid4(), tick),
                )
        # the (trigger, period) firing identity is unique: the claim rule's backstop
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                    "period_start, fired_at, tick_id, effect_mode) VALUES "
                    "(%s, 'v3-daily-summary', 'calendar', '2026-11-18', now(), now(), %s, 'ATOMIC')",
                    (uuid.uuid4(), tick),
                )
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
                    "state, started_at, tick_id) VALUES "
                    "(%s, 'w12-gpu-janitor', '12346', 'gpu_janitor_sweep', 'PENDING', now(), %s)",
                    (uuid.uuid4(), tick),
                )

        # --- guards: identity immutability, append-only, TRUNCATE, integer numbers ----
        # identity columns refuse UPDATE; the tick's mutable close columns stay writable
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE scheduler_ticks SET host = 'other-host'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE scheduler_ticks SET pid = 1")
        conn.execute("UPDATE scheduler_ticks SET finished_at = now(), status = 'FAILED'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE scheduler_firings SET fired_at = now() + interval '1 hour'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE scheduler_effect_intents SET trigger_id = 'x-other'")
        # intent state IS the mutable part (PENDING -> COMPLETED)
        conn.execute(
            "UPDATE scheduler_effect_intents SET state = 'COMPLETED', failure_kind = NULL, "
            "finished_at = now()"
        )
        for table in ("scheduler_ticks", "scheduler_firings", "scheduler_effect_intents"):
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(f"DELETE FROM {table}")  # noqa: S608
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(f"TRUNCATE {table}")  # noqa: S608
        # non-integer numbers anywhere in a row are refused (jsonb arms shown)
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute("UPDATE scheduler_ticks SET fired = '[1.5]'::jsonb")
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
                    "state, started_at, tick_id, summary) VALUES "
                    "(%s, 'x-float', '1', 'x_effect', 'PENDING', now(), %s, "
                    "'{\"micro_usd\": 1.5}'::jsonb)",
                    (uuid.uuid4(), tick),
                )

        # the partial PENDING index exists (the recovery pass's scan)
        indexed = conn.execute(
            "SELECT count(*) FROM pg_indexes WHERE indexname = 'scheduler_effect_intents_pending'"
        ).fetchone()[0]
        assert indexed == 1

    assert EXPECTED_TABLES <= _tables(dsn)


def test_a6c_0060_provider_qualifications_upgrade(pg_server_dsn: str) -> None:
    """A-T16 (A6c part): 0060 applies on a populated V1 database (A1 pattern).

    V1 seasons/episodes/approvals/jobs are seeded at the V1 acceptance point on a
    0050 database; migrating to head applies only 0060; every pre-existing row of
    every pre-existing table survives compared (schema_migrations excepted — it
    gains the 0060 row); the applied 0001-0050 checksums are unchanged; the
    qualification table lands empty with the full M/0017 guard set (identity
    immutability on every column, DELETE/TRUNCATE refused, the integer-numbers
    trigger installed — the table has no numeric/jsonb column, so the guard is
    vacuously satisfied and the test proves its installation), the CHECK matrix
    holds (provider/hash shapes, evidence length, expires > qualified), and two
    rows for one identity coexist (supersession by insertion, never by update).
    """
    from microdrama.testing.seed import (
        seed_episode,
        seed_gate1_approval,
        seed_job,
        seed_owner,
        seed_season,
    )

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0050")[-1] == "0050"
    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            # SEASON_APPROVED seeds its own Gate 1 approval (the V1 acceptance
            # point); a second, unapproved season carries a distinct approval row.
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            second = seed_season(tx, owner_id=owner, state="PROPOSED")
            seed_gate1_approval(tx, second, "a" * 64, owner_id=owner)
            seed_job(tx, semantic_key="a6c-mig-job")
        with db.transaction(readonly=True) as tx:
            before_tables = {
                r["table_name"]
                for r in tx.fetchall(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
                )
            }
            before_rows = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in sorted(before_tables - {"schema_migrations"})
            }
            before_checksums = {
                r["version"]: r["checksum"]
                for r in tx.fetchall("SELECT version, checksum FROM schema_migrations")
            }

    assert migrate(dsn) == ["0060", "0070", "0080", "0081", "0082", "0083"]

    with Database(dsn) as db:
        with db.transaction(readonly=True) as tx:
            for table, rows in before_rows.items():
                after = [dict(r) for r in tx.fetchall(f"SELECT * FROM {table} ORDER BY 1")]  # noqa: S608
                assert after == rows, f"{table} changed across the 0060 upgrade"
            after_checksums = {
                r["version"]: r["checksum"]
                for r in tx.fetchall("SELECT version, checksum FROM schema_migrations")
            }
            assert {  # noqa: E501
                v: c
                for v, c in after_checksums.items()
                if v not in ("0060", "0070", "0080", "0081", "0082", "0083")
            } == (before_checksums)
            assert tx.fetchval("SELECT count(*) FROM provider_qualifications") == 0
        assert all(state == "APPLIED" for _, _, state in status(dsn))
        assert EXPECTED_TABLES <= _tables(dsn)

    with psycopg.connect(dsn) as conn:

        def insert_qual(
            *,
            provider: str = "llm-gateway",
            h: str = "b" * 64,
            qualified: str = "now() - interval '1 hour'",
            expires: str = "now() + interval '30 days'",
            evidence: str = "A0-LIVE-REPORT.md",
        ) -> None:
            conn.execute(
                "INSERT INTO provider_qualifications (id, provider, configuration_hash, "
                "evidence_ref, qualified_at, expires_at) "
                f"VALUES (%s, %s, %s, %s, {qualified}, {expires})",
                (uuid.uuid4(), provider, h, evidence),
            )

        # two rows for one identity coexist: supersession by insertion (A6c note §5)
        insert_qual(qualified="now() - interval '2 days'", expires="now() + interval '5 days'")
        insert_qual(qualified="now() - interval '1 hour'", expires="now() + interval '30 days'")
        # a second provider identity
        insert_qual(provider="telegram", h="c" * 64)

        # --- CHECK matrix ----------------------------------------------------------------
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                insert_qual(provider="Llm-Gateway")  # provider grammar is lowercase
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                insert_qual(h="zz")  # configuration hash must be 64 lowercase hex
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                insert_qual(evidence="")  # evidence ref is non-empty, bounded
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                insert_qual(
                    qualified="now() - interval '1 hour'", expires="now() - interval '2 hours'"
                )  # expiry must be after qualification

        # --- guards: identity immutability, append-only, TRUNCATE, trigger installation ---
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE provider_qualifications SET provider = 'telegram'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute(
                    "UPDATE provider_qualifications SET configuration_hash = %s", ("d" * 64,)
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE provider_qualifications SET evidence_ref = 'other.md'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute(
                    "UPDATE provider_qualifications SET expires_at = now() + interval '1 year'"
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("DELETE FROM provider_qualifications")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("TRUNCATE provider_qualifications")
        installed = {
            r[0]
            for r in conn.execute(
                "SELECT tgname FROM pg_trigger WHERE tgrelid = 'provider_qualifications'::regclass "
                "AND NOT tgisinternal"
            ).fetchall()
        }
        assert installed == {
            "provider_qualifications_identity_immutable",
            "provider_qualifications_no_delete",
            "provider_qualifications_no_truncate",
            "provider_qualifications_integer_numbers",
        }
        indexed = conn.execute(
            "SELECT count(*) FROM pg_indexes WHERE indexname = 'provider_qualifications_identity'"
        ).fetchone()[0]
        assert indexed == 1


# --- B1 (0080-0083): the V3 story tables (B-T1 migration half + the B1-1 DDL clauses) ---------------


def test_b1_populated_v1_v2_upgrade_through_b1(pg_server_dsn: str) -> None:
    """B-T1 (migration half, B1 §9): 0080-0083 apply on a populated V1+V2 database.

    V1 rows are seeded through ``S/testing/seed.py`` — a season whose approved
    scope carries the historical ``expected_episode_count = 6`` (inside the frozen
    1-10 rule), two episodes, the Gate-1 approval, a job (C-N15). The committed
    V2 example builders write an ``EpisodePack`` with ``duration_target_ms =
    240_000`` (inside the frozen 180-300 s band) plus its ``SecretLedger`` and
    ``SeasonStoryLedger`` companions. After migrating through B-1..B-4: every
    V1/V2 record still validates under its own schema, recomputed hashes are
    byte-identical, no row was deleted or rewritten, the applied 0001-0070
    checksums are unchanged, and the four B1 tables are guarded and in the
    catalog.
    """
    from microdrama.contracts.examples import (
        season_scope,
        v2_episode_pack,
        v2_season_story_ledger,
        v2_secret_ledger,
    )
    from microdrama.contracts.season import SeasonScope
    from microdrama.contracts.v2 import EpisodePack
    from microdrama.testing.seed import seed_episode, seed_job, seed_owner, seed_season

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn, target="0070")[-1] == "0070"

    historical_scope = SeasonScope.model_validate(
        {**season_scope().model_dump(mode="json"), "expected_episode_count": 6}
    )
    base_pack = v2_episode_pack()
    historical_pack = EpisodePack.seal(
        **{
            **base_pack.model_dump(mode="python", exclude={"content_sha256"}),
            "duration_target_ms": 240_000,
        }
    )
    assert historical_pack.duration_target_ms == 240_000  # inside the frozen V2 band
    companions = (v2_secret_ledger(), v2_season_story_ledger())

    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(
                tx,
                owner_id=owner,
                state="SEASON_APPROVED",
                approved_scope_hash=canonical_hash(historical_scope),
            )
            seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
            seed_episode(tx, season_id, number=2, state="PLANNED")
            seed_job(tx, semantic_key="b1:v1-job")
            for record in (historical_pack, *companions):
                tx.execute(
                    "INSERT INTO v2_contract_documents "
                    "(contract_type, record_id, version, payload, payload_sha256, "
                    "valid_from, current) VALUES (%s, %s, %s, %s, %s, %s, true)",
                    (
                        type(record).__name__,
                        record.record_id,
                        record.version,
                        jsonb(record.model_dump(mode="json")),
                        canonical_hash(record),
                        record.valid_from,
                    ),
                )
        with db.transaction(readonly=True) as tx:
            before_tables = {
                r["table_name"]
                for r in tx.fetchall(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
                )
            }
            before_rows = {
                t: [dict(r) for r in tx.fetchall(f"SELECT * FROM {t} ORDER BY 1")]  # noqa: S608
                for t in sorted(before_tables - {"schema_migrations"})
            }
            before_checksums = {
                r["version"]: r["checksum"]
                for r in tx.fetchall("SELECT version, checksum FROM schema_migrations")
            }

    assert migrate(dsn) == ["0080", "0081", "0082", "0083"]

    with Database(dsn) as db:
        with db.transaction(readonly=True) as tx:
            for table, rows in before_rows.items():
                after = [dict(r) for r in tx.fetchall(f"SELECT * FROM {table} ORDER BY 1")]  # noqa: S608
                assert after == rows, f"{table} changed across the B1 upgrade"
            after_checksums = {
                r["version"]: r["checksum"]
                for r in tx.fetchall("SELECT version, checksum FROM schema_migrations")
            }
            assert {
                v: c
                for v, c in after_checksums.items()
                if v not in ("0080", "0081", "0082", "0083")
            } == before_checksums
            # every stored V2 document re-validates under schema 2.0 and its
            # recomputed hash is byte-identical
            for record in (historical_pack, *companions):
                stored = tx.fetchone(
                    "SELECT payload, payload_sha256 FROM v2_contract_documents "
                    "WHERE record_id = %s AND current",
                    (record.record_id,),
                )
                assert stored is not None
                readback = type(record).model_validate(stored["payload"])
                assert (
                    stored["payload_sha256"] == canonical_hash(readback) == canonical_hash(record)
                )
                assert readback == record
            # the V1 scope still validates and still hashes to the stored value
            assert canonical_hash(SeasonScope.model_validate(historical_scope.model_dump())) == (
                tx.fetchval("SELECT approved_scope_hash FROM seasons WHERE id = %s", (season_id,))
            )
            for table in (
                "v3_story_documents",
                "v3_generation_rounds",
                "v3_llm_prompts",
                "v3_episode_story_bindings",
            ):
                assert tx.fetchval(f"SELECT count(*) FROM {table}") == 0  # noqa: S608
        assert all(state == "APPLIED" for _, _, state in status(dsn))
        assert EXPECTED_TABLES <= _tables(dsn)


def _b1_document_values(
    key: str,
    *,
    contract_type: str = "intake",
    version: int = 1,
    payload: object | None = None,
    content_sha256: str | None = None,
    planning_scope_id: uuid.UUID | None = None,
    valid_until=None,
) -> tuple:
    from datetime import timedelta

    body = {"schema_version": "3.0", "idea_line": f"idea {key}"}
    if isinstance(payload, dict):
        body = payload
    valid_from = datetime.now(tz=UTC)
    until = valid_from - timedelta(hours=1) if valid_until == "past" else valid_until
    return (
        contract_type,
        uuid.uuid5(uuid.NAMESPACE_URL, key),
        version,
        psycopg.types.json.Jsonb(body)
        if not isinstance(payload, psycopg.types.json.Json)
        else payload,
        content_sha256 or "a" * 64,
        planning_scope_id or uuid.uuid4(),
        valid_from,
        until,
    )


_B1_DOCUMENT_INSERT = (
    "INSERT INTO v3_story_documents (contract_type, record_id, version, payload, "
    "content_sha256, planning_scope_id, valid_from, valid_until) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
)


def test_b1_v3_story_documents_ddl_guards(pg_server_dsn: str) -> None:
    """B-T2 (B1-1 DDL clauses): the document table's immutability is the DDL's.

    Only ``current`` may change on an existing row: an UPDATE touching each frozen
    column in turn is refused (identity, content, scope, timestamps, validity
    window), while the ``current`` flip succeeds. The schema-version CHECK
    requires an explicitly present JSON string: a missing key, a JSON null and a
    non-string value are all refused on INSERT. The slug allowlist, the version
    floor, the hash shape, the PK, the one-current partial unique index and the
    no-delete/no-truncate/integer-numbers guards all hold.
    """
    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn) == [m.version for m in discover()]  # fresh create reaches the B1 tail

    with psycopg.connect(dsn) as conn:
        legal = _b1_document_values("b1-ddl-legal")
        with conn.transaction():
            conn.execute(_B1_DOCUMENT_INSERT, legal)

        # every frozen column refuses UPDATE; only `current` may flip (B1-1)
        frozen_updates = {
            "contract_type": "SET contract_type = 'bible'",
            "record_id": "SET record_id = gen_random_uuid()",
            "version": "SET version = 2",
            "payload": "SET payload = payload || '{\"x\": 1}'",
            "content_sha256": f"SET content_sha256 = {'b' * 64!r}",
            "planning_scope_id": "SET planning_scope_id = gen_random_uuid()",
            "valid_from": "SET valid_from = now()",
            "valid_until": "SET valid_until = now()",
            "created_at": "SET created_at = now()",
        }
        for _column, mutation in frozen_updates.items():
            with pytest.raises(psycopg.Error):
                with conn.transaction():
                    conn.execute(
                        f"UPDATE v3_story_documents {mutation} WHERE record_id = %s",  # noqa: S608
                        (legal[1],),
                    )
        with conn.transaction():
            conn.execute(
                "UPDATE v3_story_documents SET current = false WHERE record_id = %s",
                (legal[1],),
            )
        assert (
            conn.execute(
                "SELECT current FROM v3_story_documents WHERE record_id = %s", (legal[1],)
            ).fetchone()[0]
            is False
        )

        # the schema-version CHECK: missing key, JSON null, non-string, wrong value
        for bad_payload in (
            psycopg.types.json.Jsonb({"idea_line": "no schema key"}),
            psycopg.types.json.Jsonb({"schema_version": None, "idea_line": "null"}),
            psycopg.types.json.Jsonb({"schema_version": 3.0}),
            psycopg.types.json.Jsonb({"schema_version": "2.0"}),
            psycopg.types.json.Jsonb(["not", "an", "object"]),
        ):
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    values = list(_b1_document_values(f"b1-ddl-bad-{uuid.uuid4().hex[:6]}"))
                    values[3] = bad_payload
                    conn.execute(_B1_DOCUMENT_INSERT, tuple(values))

        # slug allowlist, version floor, hash shape, validity window, PK, one-current
        for kwargs, error in (
            ({"key": "b1-ddl-slug1", "contract_type": "Intake"}, psycopg.errors.CheckViolation),
            ({"key": "b1-ddl-slug2", "contract_type": "concept"}, psycopg.errors.CheckViolation),
            ({"key": "b1-ddl-ver", "version": 0}, psycopg.errors.CheckViolation),
            ({"key": "b1-ddl-sha", "content_sha256": "zz"}, psycopg.errors.CheckViolation),
            (
                {"key": "b1-ddl-window", "valid_until": "past"},
                psycopg.errors.CheckViolation,
            ),
            (
                {"key": "b1-ddl-legal"},  # same (type, record_id, version) PK
                psycopg.errors.UniqueViolation,
            ),
        ):
            with pytest.raises(error):
                with conn.transaction():
                    conn.execute(_B1_DOCUMENT_INSERT, _b1_document_values(**kwargs))
        # the predecessor flip made `current` false above, so a fresh version at
        # current=true is legal — and a second current row for one record is not
        with conn.transaction():
            conn.execute(
                _B1_DOCUMENT_INSERT,
                _b1_document_values("b1-ddl-legal", version=2),
            )
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():  # a second current row for one record
                conn.execute(
                    _B1_DOCUMENT_INSERT,
                    _b1_document_values("b1-ddl-legal", version=2, content_sha256="d" * 64),
                )

        # append-only discipline: no DELETE, no TRUNCATE, integer numbers only
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("DELETE FROM v3_story_documents WHERE record_id = %s", (legal[1],))
        with pytest.raises(psycopg.Error), conn.transaction():
            conn.execute("TRUNCATE v3_story_documents")
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                values = list(_b1_document_values("b1-ddl-float"))
                values[3] = psycopg.types.json.Jsonb({"schema_version": "3.0", "n": 1.5})
                conn.execute(_B1_DOCUMENT_INSERT, tuple(values))


def test_b1_counter_registry_and_bindings_ddl(pg_server_dsn: str) -> None:
    """B-T2 (DDL clauses): the counter, prompt-registry and binding tables.

    The generation-round counter keeps its scope identity immutable while the
    round itself advances (the race-free UPDATE ... +1 under the scope lock) and
    never accepts a value below 1. The prompt registry admits only its
    owner_package vocabulary (B2-B5; no B1 rows) and is append-only. The binding
    table enforces both fence floors and the UNIQUE (episode_id,
    content_revision) rule — later amendments append at the new content_revision.
    """
    import hashlib

    from microdrama.testing.seed import seed_episode, seed_owner, seed_season

    dsn = _fresh_db(pg_server_dsn)
    assert migrate(dsn) == [m.version for m in discover()]
    with Database(dsn) as db:
        with db.transaction() as tx:
            owner = seed_owner(tx)
            season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
            episode_id = seed_episode(tx, season_id)
            approval_id = tx.fetchval(
                "SELECT approval_event_id FROM seasons WHERE id = %s", (season_id,)
            )

    with psycopg.connect(dsn) as conn:
        # --- v3_generation_rounds: lazy create, advance, identity immutability ---
        scope = uuid.uuid4()
        with conn.transaction():
            conn.execute(
                "INSERT INTO v3_generation_rounds (planning_scope_id, generation_round) "
                "VALUES (%s, 1)",
                (scope,),
            )
        advanced = conn.execute(
            "UPDATE v3_generation_rounds SET generation_round = generation_round + 1 "
            "WHERE planning_scope_id = %s RETURNING generation_round",
            (scope,),
        ).fetchone()[0]
        assert advanced == 2
        with conn.transaction():
            conn.execute(
                "UPDATE v3_generation_rounds SET updated_at = now() WHERE planning_scope_id = %s",
                (scope,),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO v3_generation_rounds (planning_scope_id, generation_round) "
                    "VALUES (%s, 0)",
                    (uuid.uuid4(),),
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute(
                    "UPDATE v3_generation_rounds SET planning_scope_id = gen_random_uuid()"
                )
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():  # one row per scope, ever
                conn.execute(
                    "INSERT INTO v3_generation_rounds (planning_scope_id, generation_round) "
                    "VALUES (%s, 5)",
                    (scope,),
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("DELETE FROM v3_generation_rounds")
        with pytest.raises(psycopg.Error), conn.transaction():
            conn.execute("TRUNCATE v3_generation_rounds")

        # --- v3_llm_prompts: vocabulary, calculated hash, append-only -------------
        text = "แนวคิด: {idea_line}"
        text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with conn.transaction():
            conn.execute(
                "INSERT INTO v3_llm_prompts (prompt_id, version, canonical_text, text_sha256, "
                "owner_package) VALUES ('b2.proposal', 1, %s, %s, 'B2')",
                (text, text_hash),
            )
        for params, error in (
            (("b2.proposal", 2, text, text_hash, "B1"), psycopg.errors.CheckViolation),
            (("B2.Proposal", 1, text, text_hash, "B2"), psycopg.errors.CheckViolation),
            (("b2.x", 0, text, text_hash, "B2"), psycopg.errors.CheckViolation),
            (("b2.x", 1, "", text_hash, "B2"), psycopg.errors.CheckViolation),
            (("b2.x", 1, text, "zz", "B2"), psycopg.errors.CheckViolation),
        ):
            with pytest.raises(error):
                with conn.transaction():
                    conn.execute(
                        "INSERT INTO v3_llm_prompts (prompt_id, version, canonical_text, "
                        "text_sha256, owner_package) VALUES (%s, %s, %s, %s, %s)",
                        params,
                    )
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO v3_llm_prompts (prompt_id, version, canonical_text, "
                    "text_sha256, owner_package) VALUES ('b2.proposal', 1, %s, %s, 'B2')",
                    (text + "x", text_hash),
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE v3_llm_prompts SET canonical_text = 'changed'")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("DELETE FROM v3_llm_prompts")
        with pytest.raises(psycopg.Error), conn.transaction():
            conn.execute("TRUNCATE v3_llm_prompts")

        # --- v3_episode_story_bindings: fences, uniqueness, append-only ----------
        def _binding(episode: uuid.UUID, content_revision: int) -> tuple:
            return (
                episode,
                season_id,
                1,
                uuid.uuid4(),
                1,
                "e" * 64,
                approval_id,
                content_revision,
                0,
            )

        _BINDING_INSERT = (
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
        )
        with conn.transaction():
            conn.execute(_BINDING_INSERT, _binding(episode_id, 0))
        # a later amendment appends at the new content_revision
        with conn.transaction():
            conn.execute(_BINDING_INSERT, _binding(episode_id, 1))
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():
                conn.execute(_BINDING_INSERT, _binding(episode_id, 1))
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():  # content_revision floor
                conn.execute(_BINDING_INSERT, _binding(episode_id, -1))
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():  # episode_number floor
                conn.execute(
                    _BINDING_INSERT,
                    (episode_id, season_id, 0, uuid.uuid4(), 1, "e" * 64, approval_id, 2, 0),
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():  # story_lock_scope_revision floor
                conn.execute(
                    _BINDING_INSERT,
                    (episode_id, season_id, 1, uuid.uuid4(), 1, "e" * 64, approval_id, 2, -1),
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():  # pack hash shape
                conn.execute(
                    _BINDING_INSERT,
                    (episode_id, season_id, 1, uuid.uuid4(), 1, "zz", approval_id, 2, 0),
                )
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("UPDATE v3_episode_story_bindings SET episode_number = 9")
        with pytest.raises(psycopg.Error):
            with conn.transaction():
                conn.execute("DELETE FROM v3_episode_story_bindings")
        with pytest.raises(psycopg.Error), conn.transaction():
            conn.execute("TRUNCATE v3_episode_story_bindings")

    assert EXPECTED_TABLES <= _tables(dsn)

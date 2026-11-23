"""``make v3-pilot`` — the offline V3 shell pilot (A6c §9; A-T17).

One reproducible offline run of the V3 shell end to end, exactly as the phase-A
tree can run it: the season is created through the real A2 command, STORY LOCK
is activated and decided through the real A1 decision transaction with a
registered **test** handler (the explicit test-world injection
``build_production_world`` refuses — never a production handler, and never a
fake-of-fakes: the world is the staging composition whose providers are the
honest T007 fakes), the test jobs (A-T8/A-T18 types) are drained by real worker
subprocesses through the real CLI, the A6b scheduler fires once, the A6a outbox
fans a real bot event out to the fake transport, and the A5 shell renders Home
and the progress poll. Output lands under ``out/v3-pilot/`` with
``run-report.json`` carrying every stage and the explicit ``mock_run: true``
label (runbooks/pilot.md's honesty table).

Offline/mock only: no paid call, no cloud resource, no public action. The
runner refuses any non-offline environment before it touches anything.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode

#: The episode count the pilot's STORY LOCK binding carries.
PILOT_EPISODES = 4

_PASSWORD = "v3-pilot-owner-password"


def _refuse_non_offline_environment() -> None:
    """The pilot is offline/mock only: a non-offline mode or any effect flag in
    the environment is refused loudly (exit 2), never silently downgraded."""
    forced = {
        "MICRODRAMA_EXECUTION_MODE": os.environ.get("MICRODRAMA_EXECUTION_MODE"),
        "MICRODRAMA_PAID_REQUESTS_ENABLED": os.environ.get("MICRODRAMA_PAID_REQUESTS_ENABLED"),
        "MICRODRAMA_CLOUD_RESOURCES_ENABLED": os.environ.get("MICRODRAMA_CLOUD_RESOURCES_ENABLED"),
        "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": os.environ.get("MICRODRAMA_PUBLIC_ACTIONS_ENABLED"),
    }
    mode = (forced.pop("MICRODRAMA_EXECUTION_MODE") or "OFFLINE_MOCK").strip().upper()
    flags_on = [
        name for name, value in forced.items() if (value or "").lower() in {"1", "true", "yes"}
    ]
    if mode != ExecutionMode.OFFLINE_MOCK.value or flags_on:
        offenders = [f"MICRODRAMA_EXECUTION_MODE={mode}", *flags_on]
        print(
            "v3-pilot refused: the shell pilot is OFFLINE_MOCK only, the environment forces "
            + "; ".join(offenders),
            file=sys.stderr,
        )
        raise SystemExit(2)


def _stage(stages: list[dict], name: str, **fields) -> dict:
    stage = {"stage": name, **fields}
    stages.append(stage)
    marker = "HUMAN" if name in ("season", "story_lock") else "auto"
    print(f"[v3-pilot] {name:<12} {json.dumps(fields, default=str)[:150]} ({marker})", flush=True)
    return stage


def _child_env(dsn: str, store_root: Path) -> dict:
    env = {key: value for key, value in os.environ.items() if key.startswith("MICRODRAMA_")}
    env.update(
        {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
            "MICRODRAMA_DATABASE_URL": dsn,
            "MICRODRAMA_OBJECT_STORE_ROOT": str(store_root),
            "MICRODRAMA_EXECUTION_MODE": ExecutionMode.OFFLINE_MOCK.value,
            "MICRODRAMA_PAID_REQUESTS_ENABLED": "false",
            "MICRODRAMA_CLOUD_RESOURCES_ENABLED": "false",
            "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "false",
            "MICRODRAMA_TEST_WORKER_WORLD": "microdrama.testing.worker_children:factory",
        }
    )
    return env


def _run_child(stages: list[dict], stage: str, *argv: str, env: dict) -> str:
    proc = subprocess.run(  # noqa: S603 - fixed argv, test-owned interpreter
        [sys.executable, "-m", *argv],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        print(proc.stdout[-2000:], file=sys.stderr)
        print(proc.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"v3-pilot: {stage} failed (exit {proc.returncode})")
    _stage(stages, stage, ok=True)
    return proc.stdout


class _StoryLockTestHandler:
    """The A1 test-handler pattern (test_commands' _GateTestHandler shape): the
    explicit ``for_testing`` registration the production world refuses. On
    APPROVE it advances the planning track and drives the real STORY LOCK
    episode-creation helper (phase A exposes it to test handlers, AR-6)."""

    def __init__(self, tracks, *, approve_to: str, episodes: int, binding_hash: str) -> None:
        from microdrama.contracts.examples import season_scope
        from microdrama.contracts.hashing import canonical_hash
        from microdrama.core.v3_gates import GateBinding

        self._tracks = tracks
        self._approve_to = approve_to
        self._episodes = episodes
        self._binding_hash = binding_hash
        self._gate_binding = GateBinding
        self._canonical_hash = canonical_hash
        self._season_scope = season_scope
        self.created: list[str] = []

    @property
    def gate(self):
        from microdrama.contracts.enums import GateType

        return GateType.STORY_LOCK

    def binding(self, tx, *, season_id, episode_id, extension_id):
        del tx, episode_id, extension_id
        return self._gate_binding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256=self._canonical_hash(self._season_scope()),
            binding_units=(),
            content_revision=-1,
            decision_revision=-1,
        )

    def conditions(self, tx, binding) -> list[str]:
        del tx, binding
        return []

    def on_decision(
        self, tx, *, principal, command, binding, approval_event_id, now, correlation_id
    ) -> None:
        from microdrama.contracts.enums import ApprovalAction

        if command.action is not ApprovalAction.APPROVE:
            return
        self._tracks.advance_planning_for_decision(
            tx,
            season_id=command.season_id,
            to=self._approve_to,
            now=now,
            correlation_id=correlation_id,
        )
        episodes = self._tracks.create_v3_episodes_in(
            tx,
            season_id=command.season_id,
            count=self._episodes,
            binding_count=self._episodes,
            binding_hash=self._binding_hash,
            now=now,
            correlation_id=correlation_id,
        )
        self.created = [str(episode) for episode in episodes]


def _decide_story_lock(db, world, principal, season_id: str, handler: _StoryLockTestHandler):
    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.contracts.examples import season_scope
    from microdrama.contracts.hashing import canonical_hash
    from microdrama.contracts.v3 import V3DecisionCommand
    from microdrama.core.v3_gates import GateHandlerRegistry, V3DecisionService

    registry = GateHandlerRegistry(for_testing=True)
    registry.register(handler)
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    binding_hash = canonical_hash(season_scope())
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx, gate=GateType.STORY_LOCK, season_id=season_id, binding_sha256=binding_hash
        )
        track = tx.fetchone(
            "SELECT revision, content_revision FROM season_tracks WHERE season_id = %s",
            (season_id,),
        )
    command = V3DecisionCommand.model_validate(
        {
            "gate": GateType.STORY_LOCK.value,
            "action": ApprovalAction.APPROVE.value,
            "season_id": season_id,
            "activation_id": str(activation),
            "expected_revision": track["revision"],
            "expected_content_revision": track["content_revision"],
            "binding_sha256": binding_hash,
            "idempotency_key": f"v3-pilot-story-lock-{uuid.uuid4().hex[:8]}",
            # B1 §5 D2: a STORY LOCK Approve names its proposal target. The
            # offline pilot has no proposal rounds — a stable synthetic slot id.
            "target": {
                "kind": "proposal",
                "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"v3-pilot-proposal:{season_id}")),
            },
        }
    )
    return service.decide(principal, uuid.UUID(season_id), command)


def run_pilot(workdir: Path) -> dict:
    """One offline V3 shell run; returns the report and writes run-report.json."""
    _refuse_non_offline_environment()
    workdir.mkdir(parents=True, exist_ok=True)
    store_root = workdir / "objects"

    from microdrama.persistence import Database, migrate
    from microdrama.pipeline.world import build_pipeline_world
    from microdrama.testing import worker_children
    from microdrama.testing.services import EphemeralPostgres

    settings = Settings(execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=store_root)
    server = EphemeralPostgres()
    dsn = server.start()
    stages: list[dict] = []
    database = None
    try:
        migrate(dsn)
        database = Database(dsn, min_size=1, max_size=8).open()
        world = build_pipeline_world(settings, database)

        # 1. the owner + the real A2 season command
        principal = world.human_owner("v3-pilot-owner", _PASSWORD)
        result = world.v3_tracks.create_v3_season(
            principal, intake_ref="v3-pilot", idempotency_key=f"v3-pilot-{uuid.uuid4().hex[:8]}"
        )
        season_id = result["season_id"]
        _stage(stages, "season", ok=True, season_id=season_id)

        # 2. STORY LOCK through the real A1 transaction with a test handler.
        # A1 ships no plain planning edges (AVAILABLE_PLANNING_EDGES is empty —
        # they activate with their phases), so the pilot seeds the track to
        # PLANNED the way every A1/A2 test does, and the gate edge (the DECIDED
        # event) performs the real PLANNED → STORY_LOCKED hop.
        with database.transaction() as tx:
            tx.execute(
                "UPDATE season_tracks SET planning_state = 'PLANNED' "
                "WHERE season_id = %s AND planning_state = 'IDEA'",
                (season_id,),
            )
        handler = _StoryLockTestHandler(
            world.v3_tracks,
            approve_to="STORY_LOCKED",
            episodes=PILOT_EPISODES,
            binding_hash="bd" * 32,
        )
        _decide_story_lock(database, world, principal, season_id, handler)
        _stage(
            stages,
            "story_lock",
            ok=True,
            action="APPROVE",
            episodes_created=len(handler.created),
        )

        # 3. test jobs on the locked season's first episode (A-T8/A-T18 types)
        worker_children.install_test_job_types()
        with database.transaction(readonly=True) as tx:
            revision = tx.fetchval(
                "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
                (handler.created[0],),
            )
        from microdrama.contracts.v3 import V3ScopedStepInput

        job_keys: list[str] = []
        with database.transaction() as tx:
            paid = world.jobs.enqueue(
                tx,
                job_type=worker_children.PAID_UNIT,
                semantic_key="v3-pilot-paid-1",
                payload=V3ScopedStepInput(
                    season_id=uuid.UUID(season_id),
                    episode_id=uuid.UUID(handler.created[0]),
                    track="production",
                    expected_content_revision=revision,
                ),
                season_id=uuid.UUID(season_id),
                episode_id=uuid.UUID(handler.created[0]),
                track="production",
                logical_work_id="v3-pilot-paid-1",
            )
            job_keys.append(str(paid.job_id))
            for job_type, key in (
                (worker_children.OK_PRODUCTION, "v3-pilot-ok-production"),
                (worker_children.OK_PUBLICATION, "v3-pilot-ok-publication"),
                (worker_children.OK_COMMUNITY, "v3-pilot-ok-community"),
            ):
                job = world.jobs.enqueue(
                    tx,
                    job_type=job_type,
                    semantic_key=key,
                    payload=worker_children.TestStepInput(note="v3-pilot"),
                )
                job_keys.append(str(job.job_id))
        _stage(stages, "enqueue", ok=True, jobs=len(job_keys))

        # 4. drain with real worker subprocesses (the real CLI + the test world)
        env = _child_env(dsn, store_root)
        _run_child(stages, "workers", "microdrama.api.worker", "--once", env=env)
        with database.transaction(readonly=True) as tx:
            counts = {
                row["status"]: row["n"]
                for row in tx.fetchall(
                    "SELECT status, count(*) AS n FROM jobs WHERE id::text = ANY(%s) "
                    "GROUP BY status",
                    (job_keys,),
                )
            }
        _stage(
            stages,
            "jobs",
            ok=counts.get("SUCCEEDED", 0) == len(job_keys),
            succeeded=counts.get("SUCCEEDED", 0),
            failed=counts.get("FAILED", 0),
            other=counts.get("RETRY_WAIT", 0) + counts.get("QUEUED", 0),
        )

        # 5. the A6b scheduler fires once (the staging composition, no flag)
        scheduler_out = _run_child(
            stages,
            "scheduler",
            "microdrama.scheduling",
            env={k: v for k, v in env.items() if k != "MICRODRAMA_TEST_WORKER_WORLD"},
        )
        scheduler_report = json.loads(scheduler_out.strip().splitlines()[-1])
        stages[-1]["errors"] = scheduler_report.get("errors", [])

        # 6. the A6a outbox fans out; the fake sender delivers
        from microdrama.notifications.composition import build_v3_dispatcher
        from microdrama.notifications.handler import DramaboxBotHandler

        dispatcher = build_v3_dispatcher(
            database,
            transport="v3-pilot",
            publish=lambda event: None,
            publish_consumers=("llm_gateway_cancel",),
            handlers=(DramaboxBotHandler(),),
        )
        dispatched = dispatcher.dispatch_pending()
        from microdrama.notifications.__main__ import build_sender

        sender = build_sender(database, settings, composition="offline")
        sender.tick()
        with database.transaction(readonly=True) as tx:
            delivered = int(
                tx.fetchval("SELECT count(*) FROM notification_attempts WHERE state = 'DELIVERED'")
                or 0
            )
            intents = int(tx.fetchval("SELECT count(*) FROM notification_intents") or 0)
        _stage(
            stages,
            "outbox",
            ok=delivered >= 1,
            dispatched=dispatched,
            intents=intents,
            delivered=delivered,
        )

        # 7. the A5 shell renders Home and the progress poll (a real owner login)
        from fastapi.testclient import TestClient

        from microdrama.api.serve import _build_app

        client = TestClient(_build_app(world), raise_server_exceptions=False)
        page = client.get("/auth/login")
        token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
        client.post(
            "/auth/login",
            data={
                "username": "v3-pilot-owner",
                "password": _PASSWORD,
                "login_csrf": token,
            },
        )
        home = client.get(f"/ui/v3/seasons/{season_id}")
        progress = client.get(f"/ui/v3/seasons/{season_id}/progress.json")
        _stage(
            stages,
            "shell",
            ok=home.status_code == 200 and progress.status_code == 200,
            home_status=home.status_code,
            progress_status=progress.status_code,
        )

        payload = {
            "mock_run": True,
            "stages": stages,
            "network_effects": {
                "paid_requests": 0,
                "cloud_resources": 0,
                "public_actions": 0,
            },
            "composition": "staging (OFFLINE_MOCK) with test handlers",
        }
        (workdir / "run-report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, default=str)
        )
        return payload
    finally:
        if database is not None:
            database.close()
        server.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="microdrama.pipeline.v3_pilot",
        description="Reproduce the offline V3 shell end to end with test handlers "
        "(no paid or public effects; every provider is the honest T007 fake).",
    )
    parser.add_argument(
        "--workdir",
        type=Path,
        default=Path("out/v3-pilot"),
        help="output directory (default: out/v3-pilot)",
    )
    args = parser.parse_args(argv)

    print("[v3-pilot] microdrama V3 shell pilot — OFFLINE_MOCK, test handlers")
    try:
        payload = run_pilot(args.workdir)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - the pilot reports failures verbatim
        print(f"[v3-pilot] FAILED: {exc}", file=sys.stderr)
        return 1
    failed = [stage for stage in payload["stages"] if stage.get("ok") is False]
    print(f"[v3-pilot] done: {len(payload['stages'])} stages, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""A-T17 (A6c §9): ``make v3-pilot`` — the V3 shell end to end, offline, with
test handlers.

One reproducible run through the real composed pieces: the real A2 season
command, the real A1 decision transaction with a registered test handler at
STORY LOCK, real worker subprocesses draining test jobs, the A6b scheduler
firing, the A6a outbox fanning a real bot event to the fake transport, and the
A5 shell rendering. Offline/mock only — the runner refuses anything else.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.db


def test_v3_pilot_runs_the_shell_end_to_end(tmp_path: Path) -> None:
    from microdrama.pipeline.v3_pilot import run_pilot

    report = run_pilot(tmp_path)
    assert report["mock_run"] is True
    assert report["network_effects"] == {
        "paid_requests": 0,
        "cloud_resources": 0,
        "public_actions": 0,
    }

    stages = {stage["stage"]: stage for stage in report["stages"]}
    # the season was created through the real A2 command
    assert stages["season"]["ok"] and stages["season"]["season_id"]
    season_id = stages["season"]["season_id"]
    # the gate was activated and decided through the real A1 transaction
    assert stages["story_lock"]["ok"]
    assert stages["story_lock"]["action"] == "APPROVE"
    assert stages["story_lock"]["episodes_created"] >= 1
    # the jobs were drained by real workers with test handlers
    assert stages["jobs"]["ok"]
    assert stages["jobs"]["succeeded"] >= 1
    assert stages["jobs"]["failed"] == 0
    # the scheduler fired (the A6b composition, one shot)
    assert stages["scheduler"]["ok"]
    assert stages["scheduler"]["errors"] == []
    # the A6a outbox fanned a real bot event out and the fake transport delivered
    assert stages["outbox"]["ok"]
    assert stages["outbox"]["delivered"] >= 1
    # the A5 shell rendered Home and the progress poll
    assert stages["shell"]["ok"]
    assert stages["shell"]["home_status"] == 200
    assert stages["shell"]["progress_status"] == 200

    written = tmp_path / "run-report.json"
    assert written.exists()
    assert json.loads(written.read_text())["mock_run"] is True


def test_v3_pilot_refuses_any_non_offline_environment(monkeypatch, tmp_path: Path) -> None:
    from microdrama.pipeline.v3_pilot import run_pilot

    monkeypatch.setenv("MICRODRAMA_EXECUTION_MODE", "PAID_BENCHMARK")
    with pytest.raises(SystemExit) as caught:
        run_pilot(tmp_path)
    assert caught.value.code == 2

"""Process-global hygiene for the v3 integration lanes (A4 verify fix, F2).

The A-T8/A-T18 test job types (``microdrama.testing.worker_children.install_test_job_types``)
and the lane-local registrations (``at8.signal``, ``at8.render.gate``) are written
into the process-global canonical map ``microdrama.contracts.jobs.JOB_SPECS_BY_TYPE``
so enqueue/claim validate against real specs. Nothing unregistered them, and the
A4 chain's verify step runs ``tests/integration/v3`` and ``tests/contract`` in ONE
pytest process (chains/a4.toml) — so the leaked registrations reached
``contract::test_job_specs`` as ``len(JOB_SPECS_BY_TYPE) == 30`` against the
canonical ``len(JOB_SPECS) == 23`` (5 + 2 = 7 leaked types).

Every test in this directory therefore leaves the registry exactly as it found
it. The dict object itself is preserved (``core.jobs`` re-exports the same
object), and every consumer here self-registers per test, so the restore cannot
starve a later test.
"""

from __future__ import annotations

import pytest

from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE


@pytest.fixture(autouse=True)
def _canonical_job_registry():
    snapshot = dict(JOB_SPECS_BY_TYPE)
    yield
    JOB_SPECS_BY_TYPE.clear()
    JOB_SPECS_BY_TYPE.update(snapshot)

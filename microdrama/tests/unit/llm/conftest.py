"""The A0 llm test-suite fixtures. The shared world lives in ``llm_world.py``
(a uniquely named module: a bare ``conftest`` import is collection-order
dependent when several suites run in one pytest invocation)."""

from __future__ import annotations

import pytest
from llm_world import LlmWorld

from microdrama.persistence import Database


@pytest.fixture()
def llm_world(db: Database) -> LlmWorld:
    return LlmWorld(db)

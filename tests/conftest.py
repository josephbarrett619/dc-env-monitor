from __future__ import annotations

from pathlib import Path

import pytest

from dc_env_monitor.config import load_config

EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "example.yaml"


@pytest.fixture
def example_config():
    return load_config(EXAMPLE)

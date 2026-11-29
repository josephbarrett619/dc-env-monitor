from __future__ import annotations

from pathlib import Path

import yaml

from dc_env_monitor.cli import main
from dc_env_monitor.sensors.simulated import SimulatedSensor
from dc_env_monitor.config import load_config
from dc_env_monitor.collector import Collector
from dc_env_monitor.alerts import Severity

EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "example.yaml"


def _write_config(tmp_path, **sensor_overrides):
    data = yaml.safe_load(EXAMPLE.read_text())
    data["sensors"] = [data["sensors"][0] | sensor_overrides]
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def test_check_ok_exit_zero():
    assert main(["--config", str(EXAMPLE), "check"]) == 0


def test_check_warning_and_down_via_collector(tmp_path, example_config):
    # Exercise exit mapping through Collector + check's severity values.
    sensor = example_config.sensors[0]
    assert isinstance(sensor, SimulatedSensor)
    sensor.inject_fault(temperature_c=28.0)
    result = Collector(example_config).poll()
    assert result.worst is Severity.WARNING
    sensor.inject_error("unreachable")
    result = Collector(example_config).poll()
    assert result.worst is Severity.DOWN
